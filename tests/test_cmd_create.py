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


if __name__ == "__main__":
    unittest.main()
