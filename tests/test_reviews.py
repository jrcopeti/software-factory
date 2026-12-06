import unittest

from tests.harness import Env

JOB = "001-add-dark-mode"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}


class MissingReviewTest(Env):
    def test_refusal_names_each_missing_reviewer_and_next_actions(self):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED)
        self.write_intake()
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "round-1" / "review-code.md").write_text("PASS\n")
        before = self.job_bytes()
        res = self.job("advance", JOB, "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("round 1 is missing reviews from: adversarial", res.stderr)
        self.assertIn("adversarial: resume it with SendMessage to write review-adversarial.md", res.stderr)
        self.assertIn("respawn", res.stderr)
        self.assertIn("needs-human", res.stderr)
        self.assertNotIn("code: resume", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_needs_human_is_legal_while_a_review_is_missing(self):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED)
        self.write_intake()
        self.set_pr(5)
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "round-1" / "review-code.md").write_text("PASS\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.job_dir(JOB) / "decision.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("adversarial", decision)


if __name__ == "__main__":
    unittest.main()
