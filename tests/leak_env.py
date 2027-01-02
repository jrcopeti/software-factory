"""The fake brain and job setup the leak check tests share."""
import json

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"
BRANCH = "test/issue-1-x"


class LeakBase(Env):
    def setUp(self):
        super().setUp()
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        (self.brain / "sources").mkdir(parents=True)
        (self.brain / "notes").mkdir()
        (self.brain / ".git").mkdir()
        (self.brain / "inbox").mkdir()
        (self.brain / "inbox" / "one").write_text("inbox\n")  # so the template's leak_extra globs both match
        (self.brain / "intents").mkdir()
        (self.brain / "intents" / "a.md").write_text("intent\n")
        self.block = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        self.n = self.block["leak_words"]
        self.run_words = [f"alpha{i}" for i in range(self.n)]
        self.secret = " ".join(self.run_words)
        (self.brain / "notes" / "idea.md").write_text(f"Intro words. {self.secret} and an end.\n")
        self.source_words = " ".join(f"beta{i}" for i in range(self.n))
        (self.brain / "sources" / "paper.md").write_text(f"{self.source_words}\n")
        (self.brain / ".git" / "config").write_text("hidden " + " ".join(f"gamma{i}" for i in range(self.n)))
        self.set_brain("~/mybrain")

    def add_brain_file(self, rel, words):
        path = self.brain / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(" ".join(words) + "\n")

    def copies(self):
        """The secret in each form the leak check still finds, by name."""
        a, b, *rest = self.run_words
        tail = " ".join(rest)
        return {"comma": f"{a}, {b} {tail}",
                "bold": f"{a} **{b}** {tail}",
                "quote": f"> {a} {b}\n> {' '.join(rest[:3])}\n> {' '.join(rest[3:])}",
                "table bar": f"{a} | {b} {tail}",
                "backticks": f"{a} `{b}` {tail}"}

    def missed_copies(self):
        """The secret in each form the leak check is known to let through, by name."""
        a, b, *rest = self.run_words
        tail = " ".join(rest)
        return {"swapped word": " ".join([*self.run_words[:-2], "other", self.run_words[-1]]),
                "joined words": f"{a}\u2014{b} {tail}"}

    def set_brain(self, path, **changes):
        self.set_config(brain={**self.block, "path": path, **changes})

    def run_gate(self, files=None, message="change", pr_body=None):
        worktree = self.make_worktree(JOB, BRANCH)
        if files:
            self.commit(worktree, files, message)
        fields = {"pr": 7} if pr_body is not None else {}
        if pr_body is not None:
            self.fixtures["prs"]["7"] = {"body": pr_body}
            self.save_fixtures()
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree), **fields)
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        (self.job_dir(JOB) / "round-1" / "checks.md").unlink(missing_ok=True)  # an earlier run's verdict
        res = self.gate(JOB)
        return res, (self.job_dir(JOB) / "round-1" / "checks.md").read_text()

    def assert_leak(self, res, checks, rel, phrase):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(checks.startswith("GATE: FAIL"), checks)
        self.assertIn("## Leak check", checks)
        self.assertIn(rel, checks)
        self.assertIn(phrase, checks)
