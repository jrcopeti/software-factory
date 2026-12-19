"""Tests of the waiting stage of `job next` and `job advance`."""

import unittest
from pathlib import Path

from tests.harness import Env
from tests.stage_env import BRANCH, JOB, NextEnv, RouteEnv


class WaitingNextTest(NextEnv):
    """`job next` at the waiting stage."""

    def test_needs_info(self):
        self.write_job(stage="needs-info")
        self.assert_next("needs-info", "none", "none")

    def test_approved_with_a_small_conflict(self):
        self.at("approved", pr=5, small_conflict={"base": "a", "head": "b", "files": ["app.py"],
                                                  "lines": 2, "small_lines": 20})
        self.assert_next("approved", f"factory/bin/job resolve-check {JOB}", "none")

    def test_approved_without_a_small_conflict(self):
        self.at("approved", pr=5)
        self.assert_next("approved", "none", "none")

    def test_approved_with_a_small_conflict_in_a_dirty_worktree(self):
        self.small_conflict()
        (self.wt / "stray.txt").write_text("x\n")
        self.assert_next("approved", "none", "the worktree has uncommitted changes or an unfinished merge: have "
                                             "the owner clean it or run `git merge --abort`, then run next again")

    def test_approved_with_a_small_conflict_mid_merge(self):
        self.small_conflict()
        git_dir = self.git("rev-parse", "--absolute-git-dir", cwd=self.wt)
        (Path(git_dir) / "MERGE_HEAD").write_text(self.head() + "\n")
        self.assert_next("approved", "none", "the worktree has uncommitted changes or an unfinished merge: have "
                                             "the owner clean it or run `git merge --abort`, then run next again")

    def test_approved_with_a_small_conflict_the_resolver_never_committed(self):
        self.small_conflict()
        self.assert_next("approved", "conflict-resolver",
                         f"<header> SMALL-CONFLICT {JOB} base={'a' * 40} files=[\"app.py\"] lines=2 small_lines=20 "
                         "model=resolver-model")

    def test_approved_with_a_small_conflict_the_resolver_committed(self):
        self.small_conflict()
        self.commit(self.wt, {"app.py": "x = 4\n"})
        self.assert_next("approved", f"factory/bin/job resolve-check {JOB}", "none")

    def test_approved_with_an_accepted_small_conflict_merge(self):
        self.small_conflict(merge="c" * 40)
        self.assert_next("approved", "none", "none")

    def test_needs_human(self):
        self.at("needs-human", pr=5)
        self.assert_next("needs-human", "none", "none")

    def test_merged(self):
        self.write_job(stage="merged", pr=5)
        self.assert_next("merged", "none", "none")


class WaitingRouteTest(RouteEnv):
    """`job advance` from the waiting stage."""

    def test_approved_refuses_the_gate_and_prose(self):
        self.at("approved", pr=5)
        self.assert_refused("approved", "none", {"gate", "prose"})

    def test_needs_human_to_prose_only_through_job_feedback(self):
        self.at("build", pr=5, owners={"prose": ["README.md"], "build": ["app.py"]})
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.write("feedback-1.md", "# Feedback 1\n\n1. [prose] README.md: say it.\n")
        before, events = self.job_bytes(), self.events()
        res = self.job("advance", JOB, "prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"job feedback {JOB}", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.events(), events)


class WaitingNoMergeTest(Env):
    def test_merged_only_when_github_says_merged(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "OPEN")
        res = self.job("advance", JOB, "merged")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.set_pr(5, "MERGED")
        res = self.job("advance", JOB, "merged")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assert_no_merge_call()


if __name__ == "__main__":
    unittest.main()
