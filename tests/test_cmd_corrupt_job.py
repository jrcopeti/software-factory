"""Tests of the `job` commands with a job folder whose job.json can't be read as a job: they refuse, naming the file."""

import unittest

from tests.harness import Env

GOOD = "001-add-dark-mode"
BAD = "002-broken-job"
BAD_PATH = f"factory/jobs/{BAD}/job.json"


class CorruptJobTest(Env):
    """One good job and one whose job.json holds bad content."""

    def setUp(self):
        super().setUp()
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(GOOD)

    def corrupt(self, content):
        self.job_dir(BAD).mkdir(parents=True)
        (self.job_dir(BAD) / "job.json").write_text(content)

    def assert_refuses(self, *args):
        before = self.job_bytes(GOOD)
        res = self.job(*args)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        self.assertIn(BAD_PATH, res.stderr)
        self.assertIn(f"repair it or move factory/jobs/{BAD} out of factory/jobs/", res.stderr)
        self.assertNotIn(str(self.repo), res.stderr)
        self.assertNotIn("Traceback", res.stdout + res.stderr)
        self.assertEqual(self.job_bytes(GOOD), before)

    def test_queue_refuses_a_lone_brace(self):
        self.corrupt("{")
        self.assert_refuses("queue")

    def test_summary_refuses_a_lone_brace(self):
        self.corrupt("{")
        self.assert_refuses("summary")

    def test_archive_all_refuses_a_lone_brace(self):
        self.corrupt("{")
        self.assert_refuses("archive", "--all")

    def test_summary_refuses_an_empty_file(self):
        self.corrupt("")
        self.assert_refuses("summary")

    def test_summary_refuses_text_that_is_not_json(self):
        self.corrupt("not json")
        self.assert_refuses("summary")

    def test_summary_refuses_a_json_list(self):
        self.corrupt("[]")
        self.assert_refuses("summary")

    def test_summary_refuses_a_job_json_it_cannot_read(self):
        (self.job_dir(BAD) / "job.json").mkdir(parents=True)
        self.assert_refuses("summary")

    def test_summary_refuses_deeply_nested_json(self):
        self.corrupt("[" * 200000)
        self.assert_refuses("summary")

    def test_create_refuses_and_makes_no_folder(self):
        self.corrupt("{")
        folders = sorted((self.repo / "factory" / "jobs").iterdir())
        self.assert_refuses("create", "1")
        self.assertEqual(sorted((self.repo / "factory" / "jobs").iterdir()), folders)

    def test_a_folder_without_job_json_is_still_ignored(self):
        self.job_dir(BAD).mkdir(parents=True)
        res = self.job("summary")
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
