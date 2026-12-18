"""Tests of the approve stage of `job next` and `job advance`."""

import unittest

from tests.stage_env import NextEnv, RouteEnv


class ApproveNextTest(NextEnv):
    """`job next` at the approve stage."""

    def test_approve_approve(self):
        self.at("approve", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_next("approved", "none", "none")

    def test_approve_approve_with_an_escalate_path(self):
        self.at("approve", pr=5)
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_next("approve", "approver", "Rewrite decision.md as ESCALATE, naming .claude/x.md: "
                                                "they match protected_paths or escalate_paths.")

    def test_approve_escalate(self):
        self.at("approve", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_next("needs-human", "none", "none")

    def test_approve_without_decision_md(self):
        self.at("approve", pr=5)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")


class ApproveRouteTest(RouteEnv):
    """`job advance` from the approve stage."""

    def test_approve_approve_goes_to_approved(self):
        self.at("approve", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_route("approved", "none")

    def test_approve_escalate_goes_to_needs_human(self):
        self.at("approve", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_route("needs-human", "none")


if __name__ == "__main__":
    unittest.main()
