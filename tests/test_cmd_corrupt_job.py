"""Tests of the `job` commands with a job folder whose job.json can't be read as a job: they refuse, naming the file."""

import json
import unittest

from tests.harness import Env

GOOD = "001-add-dark-mode"
BAD = "002-broken-job"
BAD_PATH = f"factory/jobs/{BAD}/job.json"
CORE_KEYS = ["id", "issue", "title", "stage", "round", "worktree", "pr", "cost_usd", "started", "ended"]


def full_job(drop=(), **fields):
    """The job write_job writes, for the bad folder, with fields changed and the keys in drop left out."""
    job = {
        "id": BAD, "issue": 2, "title": "A broken job", "issue_url": "https://example.invalid/issues/2",
        "pr": None, "pr_url": None, "branch": None, "worktree": f".worktrees/{BAD}",
        "stage": "intake", "round": 0, "round_limit": 3,
        "intake": None, "agents": None, "gate": None, "reviews": {},
        "cost_usd": 0.0, "started": "2026-01-01T00:00:00Z", "ended": None,
    }
    job.update(fields)
    for key in drop:
        del job[key]
    return json.dumps(job)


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
        return res

    def assert_refuses_naming(self, problems, *args):
        """Refuses, and stderr names each problem, such as "pr missing", in the order given."""
        res = self.assert_refuses(*args)
        for problem in problems:
            self.assertIn(problem, res.stderr)
        at = [res.stderr.index(problem) for problem in problems]
        self.assertEqual(at, sorted(at))
        return res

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

    def test_summary_refuses_a_cost_that_is_nan(self):
        self.corrupt(full_job(cost_usd=float("nan")))
        self.assertIn("cannot read or parse", self.assert_refuses("summary").stderr)

    def test_summary_refuses_a_cost_beyond_a_float(self):
        self.corrupt(full_job(cost_usd="COST").replace('"COST"', "1e999"))
        self.assertIn("cannot read or parse", self.assert_refuses("summary").stderr)

    def test_create_refuses_and_makes_no_folder(self):
        self.corrupt("{")
        folders = sorted((self.repo / "factory" / "jobs").iterdir())
        self.assert_refuses("create", "1")
        self.assertEqual(sorted((self.repo / "factory" / "jobs").iterdir()), folders)

    def test_queue_refuses_an_empty_object_naming_every_core_key(self):
        self.corrupt("{}")
        self.assert_refuses_naming([f"{key} missing" for key in CORE_KEYS], "queue")

    def test_summary_refuses_an_empty_object_naming_every_core_key(self):
        self.corrupt("{}")
        self.assert_refuses_naming([f"{key} missing" for key in CORE_KEYS], "summary")

    def test_archive_all_refuses_an_empty_object_naming_every_core_key(self):
        self.corrupt("{}")
        self.assert_refuses_naming([f"{key} missing" for key in CORE_KEYS], "archive", "--all")

    def test_summary_refuses_a_round_that_is_text(self):
        self.corrupt(full_job(round="1"))
        self.assert_refuses_naming(["round wrong type"], "summary")

    def test_summary_refuses_an_issue_that_is_true(self):
        self.corrupt(full_job(issue=True))
        self.assert_refuses_naming(["issue wrong type"], "summary")

    def test_summary_refuses_a_cost_that_is_false(self):
        self.corrupt(full_job(cost_usd=False))
        self.assert_refuses_naming(["cost_usd wrong type"], "summary")

    def test_summary_refuses_a_job_without_pr(self):
        self.corrupt(full_job(drop=["pr"]))
        res = self.assert_refuses_naming(["pr missing"], "summary")
        self.assertNotIn("issue", res.stderr)

    def test_summary_refuses_an_id_that_names_another_folder(self):
        self.corrupt(full_job(id=GOOD))
        self.assert_refuses_naming(["id not the folder name"], "summary")

    def test_a_job_with_null_pr_and_ended_and_an_extra_key_still_loads(self):
        self.corrupt(full_job(pr=None, ended=None, extra="kept"))
        res = self.job("summary")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_job_with_a_whole_number_cost_still_loads(self):
        self.corrupt(full_job(cost_usd=3))
        res = self.job("summary")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_job_that_starts_with_a_byte_order_mark_loads(self):
        self.corrupt("\ufeff" + full_job())
        res = self.job("summary")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_folder_without_job_json_is_still_ignored(self):
        self.job_dir(BAD).mkdir(parents=True)
        res = self.job("summary")
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
