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


class QueueNoArchiveTest(Env):
    def test_queue_archives_nothing(self):
        self.set_config(dashboard={"pr_state_cache_seconds": 60, "archive_after_days": 1})
        self.add_issue(1, "Add dark mode to the app")
        self.write_job("001-a", issue=1, stage="merged", round=1, ended="2020-01-01T00:00:00Z")
        before = self.job_bytes("001-a")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_bytes("001-a"), before)
        self.assertFalse((self.job_dir("001-a") / "events.jsonl").exists())


class QueueOldConflictsBlockTest(Env):
    def test_queue_ignores_a_conflicts_block(self):
        self.add_issue(1, "Add dark mode to the app")
        before = self.job("queue").stdout
        self.assertTrue(before.startswith("new\t1\t"), before)
        for block in ({"small_lines": 20, "model": "sonnet"}, {"small_lines": 0, "model": "two words"}, 5, None):
            with self.subTest(block=block):
                self.set_config(conflicts=block)
                res = self.job("queue")
                self.assertEqual((res.returncode, res.stdout), (0, before), res.stderr)


class QueueHoldNoteTest(Env):
    def rows(self):
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        return {line.split("\t")[1]: line.split("\t") for line in res.stdout.splitlines()}

    def test_behind_an_issue_with_nothing_running(self):
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        row = self.rows()["2"]
        self.assertEqual(row[0], "hold")
        self.assertEqual(row[-1], "concurrency 1 reached: behind 1 issue")

    def test_a_running_job_is_in_use(self):
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build", round=1)
        row = self.rows()["2"]
        self.assertEqual(row[0], "hold")
        self.assertEqual(row[-1], "concurrency 1 reached: 1 in use")

    def test_an_approved_job_is_in_use(self):
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5)
        row = self.rows()["2"]
        self.assertEqual(row[0], "hold")
        self.assertEqual(row[-1], "concurrency 1 reached: 1 in use")

    def test_in_use_and_behind_at_2(self):
        for n, title in ((1, "Add dark mode to the app"), (2, "Fix the login page"), (3, "Rename the config")):
            self.add_issue(n, title)
        self.set_config(concurrency=2)
        self.write_job(stage="build", round=1)
        rows = self.rows()
        self.assertEqual(rows["2"][0], "new")
        self.assertEqual(rows["3"][0], "hold")
        self.assertEqual(rows["3"][-1], "concurrency 2 reached: 1 in use, behind 1 issue")


if __name__ == "__main__":
    unittest.main()
