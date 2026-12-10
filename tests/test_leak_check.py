"""The leak check in gate, job and preflight, on a fake brain under a temporary HOME."""

import json
import sys

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"
BRANCH = "test/issue-1-x"


class LeakBase(Env):
    def setUp(self):
        super().setUp()
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        (self.brain / "sources").mkdir(parents=True)
        (self.brain / ".git").mkdir()
        self.block = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        self.n = self.block["leak_words"]
        self.run_words = [f"alpha{i}" for i in range(self.n)]
        self.secret = " ".join(self.run_words)
        (self.brain / "notes.md").write_text(f"Intro words. {self.secret} and an end.\n")
        self.source_words = " ".join(f"beta{i}" for i in range(self.n))
        (self.brain / "sources" / "paper.md").write_text(f"{self.source_words}\n")
        (self.brain / ".git" / "config").write_text("hidden " + " ".join(f"gamma{i}" for i in range(self.n)))
        self.set_brain("~/mybrain")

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
        res = self.gate(JOB)
        return res, (self.job_dir(JOB) / "round-1" / "checks.md").read_text()

    def assert_leak(self, res, checks, rel, phrase):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(checks.startswith("GATE: FAIL"), checks)
        self.assertIn("## Leak check", checks)
        self.assertIn(rel, checks)
        self.assertIn(phrase, checks)


class GateLeakTest(LeakBase):
    def test_added_line_fails(self):
        res, checks = self.run_gate({"a.txt": f"x {self.secret} y\n"})
        self.assert_leak(res, checks, "notes.md", self.secret)
        self.assertIn("added lines", checks)
        self.assertIn("notes.md", res.stdout)

    def test_pr_body_fails(self):
        res, checks = self.run_gate({"a.txt": "clean\n"}, pr_body=f"See {self.secret}")
        self.assert_leak(res, checks, "notes.md", self.secret)
        self.assertIn("PR body", checks)

    def test_unreadable_pr_body_fails(self):
        self.fixtures["prs"] = {}  # the fake gh fails on an unknown PR
        self.save_fixtures()
        worktree = self.make_worktree(JOB, BRANCH)
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree), pr=7)
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        res = self.gate(JOB)
        checks = (self.job_dir(JOB) / "round-1" / "checks.md").read_text()
        self.assertEqual(res.returncode, 1)
        self.assertIn("could not be read", checks)

    def test_commit_message_fails(self):
        res, checks = self.run_gate({"a.txt": "clean\n"}, message=f"feat: {self.secret}")
        self.assert_leak(res, checks, "notes.md", self.secret)
        self.assertIn("commit messages", checks)

    def test_shorter_run_passes(self):
        res, checks = self.run_gate({"a.txt": " ".join(self.run_words[:-1]) + "\n"}, pr_body="clean")
        self.assertEqual(res.returncode, 0, checks)
        self.assertTrue(checks.startswith("GATE: PASS"))

    def test_case_and_whitespace_fail(self):
        res, checks = self.run_gate({"a.txt": "  ".join(self.run_words).upper() + "\n"})
        self.assert_leak(res, checks, "notes.md", self.secret)

    def test_run_across_added_lines_fails(self):
        half = self.n // 2
        text = " ".join(self.run_words[:half]) + "\n\n" + " ".join(self.run_words[half:]) + "\n"
        res, checks = self.run_gate({"a.txt": text})
        self.assert_leak(res, checks, "notes.md", self.secret)

    def test_removed_line_passes(self):
        self.commit(self.repo, {"old.txt": f"{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        # the same text leaves the base, so it is no longer "already in the base" either
        worktree = self.make_worktree(JOB, BRANCH)
        self.commit(worktree, {"old.txt": None})
        self.write_job(JOB, stage="gate", round=1, branch=BRANCH, worktree=str(worktree))
        (self.job_dir(JOB) / "round-1").mkdir(exist_ok=True)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_run_already_in_base_passes(self):
        self.commit(self.repo, {"old.txt": f"{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")
        res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_source_fails_until_allowed(self):
        res, checks = self.run_gate({"a.txt": f"{self.source_words}\n"})
        self.assert_leak(res, checks, "sources/paper.md", self.source_words)
        self.set_brain("~/mybrain", leak_allow=["beta3 beta4"])
        self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
        self.git("branch", "-D", BRANCH)
        res, checks = self.run_gate({"a.txt": f"{self.source_words}\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_git_folder_of_brain_is_skipped(self):
        res, checks = self.run_gate({"a.txt": " ".join(f"gamma{i}" for i in range(self.n)) + "\n"})
        self.assertEqual(res.returncode, 0, checks)

    def test_no_brain_passes(self):
        for change in ("drop", "null"):
            with self.subTest(change):
                if change == "drop":
                    path = self.repo / "factory" / "config.json"
                    config = json.loads(path.read_text())
                    del config["brain"]
                    path.write_text(json.dumps(config))
                else:
                    self.set_brain(None)
                res, checks = self.run_gate({"a.txt": f"{self.secret}\n"})
                self.assertEqual(res.returncode, 0, checks)
                self.assertNotIn("Leak check", checks)
                self.git("worktree", "remove", "--force", self.repo / ".worktrees" / JOB)
                self.git("branch", "-D", BRANCH)


class CommentTest(LeakBase):
    def intake(self, text):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        path = self.job_dir(JOB) / "intake.md"
        path.write_text(path.read_text() + f"\n{text}\n")
        return self.job("advance", JOB, "needs-info")

    def posts(self):
        return [c for c in self.gh_calls() if c[:2] == ["issue", "comment"]]

    def test_leak_posts_nothing(self):
        res = self.intake(f"Copied: {self.secret}")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("notes.md", res.stderr)
        self.assertEqual([], self.posts())

    def test_clean_comment_posts(self):
        res = self.intake("Nothing private here.")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))

    def test_no_brain_posts(self):
        self.set_brain(None)
        res = self.intake(f"Copied: {self.secret}")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))


class PreflightTest(LeakBase):
    def preflight(self):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])

    def leak_lines(self, res):
        return [l for l in res.stdout.splitlines() if "brain leak" in l]

    def track(self):
        self.commit(self.repo, {"docs/old.md": f"first line\n{self.secret}\n"}, "add old")
        self.git("push", "-q", "origin", "main")
        self.git("fetch", "-q", "origin")

    def test_warns_about_base_leak_and_still_exits_the_same(self):
        self.set_brain("~/mybrain", leak_allow=[self.run_words[3]])
        clean = self.preflight()
        self.track()
        self.assertEqual([], self.leak_lines(clean))
        self.set_brain("~/mybrain")
        res = self.preflight()
        lines = self.leak_lines(res)
        self.assertEqual(1, len(lines), res.stdout)
        self.assertIn("docs/old.md:2", lines[0])
        self.assertIn("notes.md", lines[0])
        self.assertEqual(clean.returncode, res.returncode)

    def test_allow_silences_the_warning(self):
        self.track()
        self.set_brain("~/mybrain", leak_allow=[f"{self.run_words[2]} {self.run_words[3]}"])
        self.assertEqual([], self.leak_lines(self.preflight()))

    def test_missing_base_ref_warns(self):
        self.git("update-ref", "-d", "refs/remotes/origin/main")
        res = self.preflight()
        self.assertIn("skipped", "\n".join(self.leak_lines(res) + [l for l in res.stdout.splitlines() if "leak" in l]))

    def test_no_brain_prints_no_leak_line(self):
        self.track()
        self.set_brain(None)
        self.assertEqual([], [l for l in self.preflight().stdout.splitlines() if "leak" in l])


class MissingBrainTest(LeakBase):
    def test_missing_directory_fails_gate_and_refuses_comment(self):
        self.set_brain("~/nowhere")
        res, checks = self.run_gate({"a.txt": "clean\n"})
        self.assertEqual(res.returncode, 1, checks)
        self.assertIn("is not a directory", checks)
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(JOB + "x", issue=1)
        self.write_intake(JOB + "x", decision="NEEDS-INFO")
        res = self.job("advance", JOB + "x", "needs-info")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual([], [c for c in self.gh_calls() if c[:2] == ["issue", "comment"]])
