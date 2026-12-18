"""Tests of the gate stage of `job next` and `job advance`."""

import unittest

from tests.stage_env import GATE, JOB, NO_OWNERS, NextEnv, RouteEnv


class GateNextTest(NextEnv):
    """`job next` at the gate stage."""

    def test_gate_without_checks_md(self):
        self.at("gate", pr=5)
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_pass(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.assert_next("review", "reviewer-code, reviewer-adversarial", "<header> Review round 1.")

    def test_gate_fail_starts_a_fix_pass(self):
        self.at("gate", pr=5)
        self.checks("FAIL")
        self.assert_next("build", "builder", "<header> Build round 1, fix pass 1. The gate failed: read round-1/checks.md "
                                             "and checks.log, fix it, push, and update build.md. It is yours because of the files changed "
                                             f"since the merge base {self.git('rev-parse', 'origin/main')[:7]}.")

    def test_gate_fail_past_max_fix_passes(self):
        self.past_max_fix_passes()
        self.assert_next("needs-human", "none", "none")

    def test_gate_with_an_unpushed_small_conflict_merge(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.write_job(**{**self.job_state(), "small_conflict": {"base": "a", "head": "b", "files": ["app.py"],
                                                                 "lines": 2, "small_lines": 20}})
        self.assert_next("gate", "none", "the merge commit was gated but not pushed: report it and stop")

    def test_gate_with_an_unpushed_small_conflict_merge_and_no_checks_md(self):
        self.at("gate", pr=5, small_conflict={"base": "a", "head": "b", "files": ["app.py"], "lines": 2,
                                              "small_lines": 20})
        self.assert_next("gate", f"factory/bin/job resolve-check {JOB}", "none")

    def test_gate_with_checks_md_for_another_commit(self):
        self.at("gate", pr=5)
        self.write("round-1/checks.md", "GATE: PASS\nCOMMIT: " + self.git("rev-parse", "origin/main") + "\n")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_with_no_gate_verdict(self):
        self.at("gate", pr=5)
        self.checks("MAYBE")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_pass_without_owners(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.drop_owners()
        self.assert_next("gate", "none", NO_OWNERS)

    def test_gate_fail_past_max_fix_passes_without_owners(self):
        self.past_max_fix_passes()
        self.drop_owners()
        self.assert_next("needs-human", "none", "none")


class GateRouteTest(RouteEnv):
    """`job advance` from the gate stage."""

    def test_gate_pass_goes_to_review(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.assert_route("review", "reviewer-code, reviewer-adversarial")

    def test_gate_fail_goes_to_a_build_fix_pass(self):
        self.at("gate", pr=5)
        self.checks("FAIL")
        self.assert_route("build", "builder")

    def test_gate_fail_past_max_fix_passes_goes_to_needs_human(self):
        self.past_max_fix_passes()
        self.assert_route("needs-human", "none")


if __name__ == "__main__":
    unittest.main()
