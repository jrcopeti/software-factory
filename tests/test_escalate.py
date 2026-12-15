import json
import unittest

from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"


class EscalatePathsTest(Env):
    def at_approve(self, decision="APPROVE", **config):
        if config:
            self.set_config(**config)
        self.add_issue(1, "Add dark mode to the app")
        wt = self.make_worktree(JOB, BRANCH)
        self.write_job(stage="approve", branch=BRANCH, round=1)
        (self.job_dir(JOB) / "decision.md").write_text(f"{decision}\n\n## Why\nok\n")
        return wt

    def assert_refused(self, name):
        before = self.job_bytes()
        res = self.job("advance", JOB, "approved")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(name, res.stderr)
        self.assertIn("Rewrite decision.md as ESCALATE", res.stderr)
        self.assertEqual(self.job_state()["stage"], "approve")
        self.assertEqual(self.job_bytes(), before)

    def test_modified_match_is_refused(self):
        wt = self.at_approve(escalate_paths=[".claude/*"])
        self.commit(wt, {".claude/agents/x.md": "x\n"})
        self.assert_refused(".claude/agents/x.md")

    def test_non_ascii_match_is_refused(self):
        wt = self.at_approve(escalate_paths=[".claude/*"])
        self.commit(wt, {".claude/agents/café.md": "x\n"})
        self.assert_refused(".claude/agents/café.md")

    def test_non_match_is_approved(self):
        wt = self.at_approve(escalate_paths=[".claude/*"])
        self.commit(wt, {"notes.txt": "x\n"})
        res = self.job("advance", JOB, "approved")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_missing_key_changes_nothing(self):
        wt = self.at_approve()
        # the harness copies the real config, which now has the key: drop it
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("escalate_paths", None)
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.commit(wt, {".claude/agents/x.md": "x\n"})
        res = self.job("advance", JOB, "approved")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_deleted_match_is_refused(self):
        self.set_config(escalate_paths=["docs/*"])
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"docs/old.md": "x\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        wt = self.at_approve()
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("merge", "-q", "--ff-only", "origin/main", cwd=wt)
        self.commit(wt, {"docs/old.md": None})
        self.assert_refused("docs/old.md")

    def test_added_match_is_refused(self):
        wt = self.at_approve(escalate_paths=["docs/*"])
        self.commit(wt, {"docs/new.md": "x\n"})
        self.assert_refused("docs/new.md")

    def test_rename_out_of_match_is_refused(self):
        self.set_config(escalate_paths=["docs/*"])
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"docs/old.md": "some content\nmore\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        wt = self.at_approve()
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("merge", "-q", "--ff-only", "origin/main", cwd=wt)
        self.git("mv", "docs/old.md", "moved.md", cwd=wt)
        self.git("commit", "-q", "-m", "mv", cwd=wt)
        self.assert_refused("docs/old.md")

    def test_needs_human_still_works(self):
        wt = self.at_approve(decision="ESCALATE", escalate_paths=[".claude/*"])
        self.commit(wt, {".claude/agents/x.md": "x\n"})
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")


if __name__ == "__main__":
    unittest.main()
