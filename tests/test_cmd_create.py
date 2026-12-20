"""Tests of the `job create` command: the job id it builds from the issue title."""

import json
import unittest

from tests.harness import Env
from tests.stage_env import ROUTED


class CreateIdTest(Env):
    """`job create` names the job `<counter>-<slug>`, with an epic step's prefix kept in capitals."""

    def create(self, title, number=1):
        self.add_issue(number, title)
        res = self.job("create", str(number))
        self.assertEqual(res.returncode, 0, res.stderr)
        job_id = res.stdout.strip()
        self.assertTrue(self.job_dir(job_id).is_dir())
        return job_id

    def test_a_prefixed_title_keeps_the_step_name(self):
        self.assertEqual(self.create("PRW-23-One decision file per round"), "001-PRW-23-one-decision-file")

    def test_a_plain_title_gives_four_lowercase_words(self):
        self.assertEqual(self.create("Smoke run (a): build only"), "001-smoke-run-a-build")

    def test_a_lowercase_prefix_is_not_a_step_name(self):
        self.assertEqual(self.create("prw-23-One decision file per round"), "001-prw-23-one-decision")

    def test_a_step_number_with_a_letter_is_kept(self):
        self.assertEqual(self.create("PFX-8f-Some name here too"), "001-PFX-8f-some-name-here")

    def test_a_prefixed_title_with_no_name_words_is_the_step_name(self):
        self.assertEqual(self.create("PRW-23-!!!"), "001-PRW-23")

    def test_titles_that_are_not_step_names_keep_todays_id(self):
        cases = {
            "P/W-23-x": "p-w-23-x", "PRW-2;3-x": "prw-2-3-x", "PR-23-a b": "pr-23-a-b",
            "PRWX-23-a": "prwx-23-a", "PRW-23 x y": "prw-23-x-y", "PRW-٢٣-x y": "prw-x-y",
            "ÄRW-23-x": "rw-23-x", "PRW-23-Ünïcode name": "PRW-23-n-code-name",
        }
        self.set_config(concurrency=len(cases))
        for n, (title, slug) in enumerate(cases.items(), 1):
            with self.subTest(title=title):
                job_id = self.create(title, n)
                self.assertEqual(job_id, f"{n:03d}-{slug}")
                self.assertRegex(job_id, r"^[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")

    def test_the_counter_counts_a_capitalised_folder(self):
        self.write_job("004-PRW-1-a-b-c", issue=9, stage="merged")
        self.assertTrue(self.create("Add dark mode to the app").startswith("005-"))

    def test_a_prefixed_job_goes_from_create_to_next_by_id_and_issue(self):
        job_id = self.create("PRW-23-One decision file per round")
        for arg in (job_id, "1"):
            res = self.job("next", arg)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), ["stage: intake", "run: intake", "prompt: <header>"])
        path = self.job_dir(job_id) / "job.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "agents": ROUTED}))
        self.write_intake(job_id)
        res = self.job("advance", job_id, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(job_id)["branch"], "feat/issue-1-prw-23-one-decision-file")
        for arg in (job_id, "1"):
            res = self.job("next", arg)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.splitlines(), ["stage: spec", "run: spec-writer", "prompt: <header>"])


class CreateByStepNameTest(Env):
    """`job create` takes a step name and finds its issue by the issue's current title."""

    def assert_creates_issue_373(self, arg):
        self.add_issue(373, "PRW-23-One decision file per round")
        res = self.job("create", arg)
        self.assertEqual(res.returncode, 0, res.stderr)
        job_id = res.stdout.strip()
        self.assertEqual(job_id, "001-PRW-23-one-decision-file")
        self.assertEqual(self.job_state(job_id)["issue"], 373)
        res = self.job("next", "373")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.splitlines(), ["stage: intake", "run: intake", "prompt: <header>"])

    def test_a_lowercase_step_name_creates_the_job_for_its_issue(self):
        self.assert_creates_issue_373("prw-23")

    def test_an_uppercase_step_name_creates_the_job_for_its_issue(self):
        self.assert_creates_issue_373("PRW-23")

    def test_a_step_name_never_matches_a_longer_one(self):
        self.add_issue(23, "PRW-23-Long one")
        self.add_issue(2, "PRW-2-Short one")
        res = self.job("create", "PRW-2")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(res.stdout.strip())["issue"], 2)

    def test_no_matching_issue_names_the_step(self):
        self.add_issue(23, "PRW-23-Long one")
        self.add_issue(9, "Fix PRW-99-the thing")
        res = self.job("create", "PRW-99")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("PRW-99", res.stderr)
        self.assertFalse(self.job_dir("001-PRW-99").exists())

    def test_two_matching_issues_list_both(self):
        self.add_issue(373, "PRW-23-One decision file per round")
        self.add_issue(374, "PRW-23-Another decision file")
        res = self.job("create", "prw-23")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("PRW-23", res.stderr)
        self.assertIn("#373", res.stderr)
        self.assertIn("#374", res.stderr)

    def test_a_closed_issue_is_refused_by_create(self):
        self.add_issue(373, "PRW-23-One decision file per round", state="CLOSED")
        res = self.job("create", "PRW-23")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("issue #373 is closed", res.stderr)

    def test_a_bad_shape_never_lists_issues(self):
        self.add_issue(23, "PRW-23-Long one")
        for arg in ("PRW-2;3", "PR-23", "PRW-23 x", "PRWX-23", "PRW-٢٣", "PRW-23\n"):
            res = self.job("create", arg)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("bad arguments", res.stderr)
            res = self.job("next", arg)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(f"no job {arg}", res.stderr)
        self.assertEqual([c for c in self.gh_calls() if c[:2] == ["issue", "list"]], [])


if __name__ == "__main__":
    unittest.main()
