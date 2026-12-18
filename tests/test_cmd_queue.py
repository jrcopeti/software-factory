"""Tests of the `job queue` command."""

import unittest

from tests.harness import Env
from tests.stage_env import BRANCH


class QueueMergedByTest(Env):
    def test_queue_sets_owner(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "MERGED")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["merged_by"], "owner")
        self.assertIn("owner", self.job("summary").stdout)

    def test_summary_without_merged_by(self):
        self.write_job()
        res = self.job("summary")
        self.assertIn("merged_by", res.stdout)


class QueueNoMergeTest(Env):
    def test_queue_marks_a_merged_pr_merged(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "MERGED")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assert_no_merge_call()


if __name__ == "__main__":
    unittest.main()
