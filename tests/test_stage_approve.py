"""Tests of the approve stage of `job next` and `job advance`."""

import json
import os
import unittest

from tests.harness import Env
from tests.stage_env import BRANCH, JOB, NextEnv, RouteEnv


class ApproveNextTest(NextEnv):
    """`job next` at the approve stage."""

    def test_approve_approve(self):
        self.at("approve", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_next("approved", "none", "none")

    def test_approve_approve_with_an_escalate_path(self):
        self.at("approve", pr=5)
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_next("approve", "approver", "Rewrite decision.md as ESCALATE, naming .claude/x.md: "
                                                "they match protected_paths or escalate_paths.")

    def test_approve_escalate(self):
        self.at("approve", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_next("needs-human", "none", "none")

    def test_approve_without_decision_md(self):
        self.at("approve", pr=5)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")


class FreshDecisionTest(RouteEnv):
    """A decision.md counts only when it was written after every review in the round's folder."""

    def at_reviewed(self, decision, age):
        """A job in approve with this decision.md and a review, the decision `age` seconds newer than the review."""
        self.at("approve", pr=5)
        self.review("code", "VERDICT: PASS\n")
        self.write("decision.md", decision)
        os.utime(self.d / "round-1" / "review-code.md", (1000, 1000))
        os.utime(self.d / "decision.md", (1000 + age, 1000 + age))

    def assert_stale(self, target):
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")
        before, events = self.job_bytes(), self.events()
        res = self.job("advance", JOB, target)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("run: approver", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.events(), events)

    def test_a_stale_approve_runs_the_approver_again(self):
        self.at_reviewed("APPROVE\n\nFine.\n", -10)
        self.assert_stale("approved")

    def test_a_stale_escalate_runs_the_approver_again(self):
        self.at_reviewed("ESCALATE\n\nThe owner decides.\n", -10)
        self.assert_stale("needs-human")

    def test_a_fresh_approve_goes_to_approved(self):
        self.at_reviewed("APPROVE\n\nFine.\n", 10)
        self.assert_route("approved", "none")

    def test_a_fresh_escalate_goes_to_needs_human(self):
        self.at_reviewed("ESCALATE\n\nThe owner decides.\n", 10)
        self.assert_route("needs-human", "none")

    def test_a_fresh_approve_with_an_escalate_path_is_rewritten(self):
        self.at_reviewed("APPROVE\n\nFine.\n", 10)
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.assert_next("approve", "approver", "Rewrite decision.md as ESCALATE, naming .claude/x.md: "
                                                "they match protected_paths or escalate_paths.")
        res = self.job("advance", JOB, "approved")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(".claude/x.md", res.stderr)


class ApproveRouteTest(RouteEnv):
    """`job advance` from the approve stage."""

    def test_approve_approve_goes_to_approved(self):
        self.at("approve", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_route("approved", "none")

    def test_approve_escalate_goes_to_needs_human(self):
        self.at("approve", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_route("needs-human", "none")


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
