"""Tests of the `job next` command and the rounds it walks."""

import unittest

from tests.stage_env import GATE, JOB, PROSE_OWNERS, NextEnv, RouteEnv


class NextNextTest(NextEnv):
    """`job next` refuses a bad call and is listed in the help."""

    def test_unknown_job_is_refused(self):
        res = self.job("next", "999-nothing")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no job 999-nothing", res.stderr)

    def test_a_non_ascii_number_is_not_an_issue_number(self):
        self.write_job()
        for arg in ("\u00b2", "\u0661"):
            res = self.job("next", arg)
            self.assertEqual(res.returncode, 1)
            self.assertIn(f"no job {arg}", res.stderr)
            self.assertNotIn("Traceback", res.stderr)

    def test_next_takes_exactly_one_job(self):
        self.write_job()
        for args in ((), (JOB, "build")):
            res = self.job("next", *args)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("bad arguments", res.stderr)

    def test_help_lists_next(self):
        self.assertIn("job next <job>", self.job("--help").stdout)

    def test_a_step_name_in_either_case_names_the_job_by_its_issue_title(self):
        self.add_issue(1, "PRW-23-One decision file per round")
        self.at("build", title="23 One decision file per round")
        by_id = self.job("next", JOB)
        self.assertEqual(by_id.returncode, 0, by_id.stderr)
        for arg in ("PRW-23", "prw-23"):
            res = self.job("next", arg)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout, by_id.stdout)

    def test_two_jobs_for_one_issue_are_listed(self):
        self.add_issue(1, "PRW-23-One decision file per round")
        self.write_job()
        self.write_job("002-PRW-23-one-decision-file")
        for arg in ("1", "PRW-23"):
            res = self.job("next", arg)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(JOB, res.stderr)
            self.assertIn("002-PRW-23-one-decision-file", res.stderr)
            self.assertEqual(res.stdout, "")


class NextRouteTest(RouteEnv):
    """`job next` and `job advance` walk a whole round."""

    def test_a_round_with_only_build_findings_skips_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n")
        self.ok("advance", JOB)
        self.ready_build(2)
        self.assert_next("gate", GATE, "none", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "gate"])
        self.assertEqual(self.job_state()["round"], 2)

    def test_a_round_with_only_prose_findings_skips_the_builder(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["round"], 2)
        self.assertEqual((self.d / "brief-add.md").read_text(), "# Brief additions\n\nnone\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 2\nreworded\n")
        self.assert_next("gate", GATE, "none", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["prose", "gate"])

    def test_a_ready_fix_pass_after_the_writer_ran_this_round_goes_to_gate(self):
        self.at("build", owners=PROSE_OWNERS)
        self.write_job(**{**self.job_state(), "prose": {"head": self.head(), "files": ["README.md"],
                                                        "mode": "brief", "round": 1, "briefed": 0}})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_build_blocked_before_the_writer_first_ran_still_gets_prose(self):
        self.feedback_round(prose_ran=False)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_prose_findings_survive_a_blocked_fix_pass(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n2. [prose] README.md reword it\n")
        self.ok("advance", JOB)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.ready_build(3)
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")

    def test_prose_findings_the_writer_handled_do_not_send_a_later_build_to_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n2. [prose] README.md reword it\n")
        self.ok("advance", JOB)
        self.ready_build(2)
        self.ok("advance", JOB)
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 2\nreworded\n")
        self.ok("advance", JOB)
        self.checks("FAIL", 2)
        self.ok("advance", JOB)
        self.ready_build(3)
        self.assert_next("gate", GATE, "none", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "prose", "gate", "build", "gate"])

    def test_feedback_with_a_brief_add_goes_to_prose(self):
        self.feedback_round()
        self.ok("brief-add", JOB, "README.md", "the colour is dark grey")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_feedback_without_a_brief_add_goes_to_gate(self):
        self.feedback_round()
        self.assert_next("gate", GATE, "none")


if __name__ == "__main__":
    unittest.main()
