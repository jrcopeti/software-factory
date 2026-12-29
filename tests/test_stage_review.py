"""Tests of the review stage of `job next` and `job advance`."""

import unittest

from tests.stage_env import ADVERSARIAL_PASS, JOB, NO_OWNERS, WHERE_I_RAN, NextEnv, RouteEnv


class ReviewNextTest(NextEnv):
    """`job next` at the review stage."""

    def test_review_missing_and_malformed(self):
        self.at("review", pr=5)
        self.review("code", "VERDICT: CHANGES\n\n## Findings\n1. fix it\n")
        self.assert_next("review", "reviewer-code, reviewer-adversarial",
                         "reviewer-code: Rewrite round-1/review-code.md: finding 1 has tag none, not [build] or "
                         "[prose]. reviewer-adversarial: Write round-1/review-adversarial.md now.")

    def test_review_all_pass(self):
        self.at("review", pr=5)
        self.checks("PASS")
        for r in ("code", "adversarial"):
            self.review(r, "VERDICT: PASS\n" + WHERE_I_RAN)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")

    def test_review_changes_before_the_limit(self):
        self.changes(1)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_review_changes_at_the_limit(self):
        self.changes(3)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 3. Round limit reached with CHANGES "
                                                "from: code.")

    def test_two_reviews_with_changes_at_the_limit_are_named_in_routing_order(self):
        self.changes(3)
        self.write("round-3/review-adversarial.md",
                   "VERDICT: CHANGES\n\n## Caused by this change\n1. [build] it breaks\n" + WHERE_I_RAN)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 3. Round limit reached with CHANGES "
                                                "from: code, adversarial.")

    def test_review_all_pass_at_the_limit(self):
        self.at("review", pr=5, round=3)
        self.checks("PASS", 3)
        self.write("round-3/review-code.md", "VERDICT: PASS\n")
        self.write("round-3/review-adversarial.md", ADVERSARIAL_PASS)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 3.")

    def test_review_all_pass_without_owners(self):
        self.at("review", pr=5)
        self.checks("PASS")
        for r in ("code", "adversarial"):
            self.review(r, "VERDICT: PASS\n" + WHERE_I_RAN)
        self.drop_owners()
        self.assert_next("review", "none", NO_OWNERS)


class ReviewRouteTest(RouteEnv):
    """`job advance` from the review stage."""

    def test_review_all_pass_goes_to_approve(self):
        self.reviewed("VERDICT: PASS\n")
        self.checks("PASS")
        self.assert_route("approve", "approver")

    def test_review_changes_with_only_build_findings_goes_to_build(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n")
        self.assert_route("build", "builder")

    def test_review_changes_with_build_and_prose_findings_goes_to_build_then_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n2. [prose] README.md reword it\n")
        self.assert_route("build", "builder")
        self.ready_build(2)
        self.assert_route("prose", "prose-writer")

    def test_review_changes_with_only_prose_findings_goes_to_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n")
        self.assert_route("prose", "prose-writer")

    def test_review_changes_at_the_limit_goes_to_approve_with_no_decision(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n", n=3)
        self.assert_route("approve", "approver")
        self.assertEqual(list(self.d.glob("decision*.md")), [])

    def test_review_changes_at_the_limit_with_only_prose_findings_goes_to_approve(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n", n=3)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 3. Round limit reached with CHANGES "
                                                "from: code.", advance=False)
        self.assert_route("approve", "approver")

    def test_a_missing_and_a_malformed_review_at_the_limit_escalate_with_the_reason(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. fix it\n", n=3)
        (self.d / "round-3/review-adversarial.md").unlink()
        self.ok("advance", JOB, "needs-human")
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual((self.d / "decision-3.md").read_text(),
                         "ESCALATE\n\n## Why\nRound 3 has missing reviews from: adversarial and malformed reviews "
                         "from: code (finding 1 has tag none, not [build] or [prose]), after one resume and one "
                         "respawn.\n")

    def test_all_pass_with_a_commit_after_the_gate_escalates_with_the_reason(self):
        self.reviewed("VERDICT: PASS\n")
        self.checks("PASS")
        gated = self.head()[:7]
        self.push({"app.py": "x = 2\n"})
        self.assert_route("needs-human", "none")
        self.assertEqual((self.d / "decision-1.md").read_text(),
                         f"ESCALATE\n\n## Why\nHEAD isn't the commit round 1's checks.md gated ({gated}): a commit "
                         "reached the branch after the gate, so the reviews passed code that was never gated. Give "
                         "feedback to build it again, or reject the job.\n")


if __name__ == "__main__":
    unittest.main()
