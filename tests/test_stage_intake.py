"""Tests of the intake stage of `job next` and `job advance`."""

import unittest

from tests.stage_env import JOB, ROUTED, NextEnv, RouteEnv


class IntakeNextTest(NextEnv):
    """`job next` at the intake stage."""

    def test_intake_without_intake_md(self):
        self.write_job()
        self.assert_next("intake", "intake", "<header>")

    def test_intake_accept_unrouted(self):
        self.write_job()
        self.write_intake()
        self.assert_next("intake", f"factory/bin/job route {JOB}", "none")

    def test_intake_accept_routed(self):
        self.write_job(agents=ROUTED)
        self.write_intake()
        self.assert_next("spec", "spec-writer", "<header>")

    def test_intake_needs_info(self):
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        self.assert_next("needs-info", "none", "none")

    def test_intake_reject(self):
        self.write_job()
        self.write_intake(decision="REJECT")
        self.assert_next("rejected", "none", "none")


class IntakeRouteTest(RouteEnv):
    """`job advance` from the intake stage."""

    def test_intake_accept_goes_to_spec(self):
        self.write_job(agents=ROUTED)
        self.write_intake()
        self.assert_route("spec", "spec-writer")


if __name__ == "__main__":
    unittest.main()
