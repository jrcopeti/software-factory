import unittest

from tests.harness import Env

JOB = "001-add-dark-mode"
ROUTED = {"reviewers": {"code": "sonnet", "spec": "sonnet", "adversarial": "sonnet"}}
OWNERS = {"prose": [], "build": ["app.py"]}


class MissingReviewTest(Env):
    def test_refusal_names_each_missing_reviewer_and_next_actions(self):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=OWNERS)
        self.write_intake()
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "round-1" / "review-code.md").write_text("PASS\n")
        before = self.job_bytes()
        res = self.job("advance", JOB, "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("round 1 is missing reviews from: spec, adversarial", res.stderr)
        self.assertIn("spec: resume it with SendMessage to write review-spec.md", res.stderr)
        self.assertIn("adversarial: resume it with SendMessage to write review-adversarial.md", res.stderr)
        self.assertIn("respawn", res.stderr)
        self.assertIn("needs-human", res.stderr)
        self.assertNotIn("code: resume", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_needs_human_is_legal_while_a_review_is_missing(self):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=OWNERS)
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


class MalformedReviewTest(Env):
    def setup_round(self, **reviews):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=OWNERS)
        self.write_intake()
        self.set_pr(5)
        (self.job_dir(JOB) / "round-1").mkdir()
        for r, text in reviews.items():
            (self.job_dir(JOB) / "round-1" / f"review-{r}.md").write_text(text)

    def test_needs_human_is_legal_while_a_review_is_malformed(self):
        self.setup_round(code="VERDICT: PASS\n", spec="VERDICT: PASS\n", adversarial="oops\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.job_dir(JOB) / "decision.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("malformed", decision)
        self.assertIn("adversarial", decision)
        self.assertNotIn("code", decision.split("malformed", 1)[1])

    def test_refusal_names_the_malformed_file_and_next_action(self):
        self.setup_round(code="VERDICT: PASS\n", spec="VERDICT: PASS\n", adversarial="oops\n")
        before = self.job_bytes()
        for stage in ("approve", "build"):
            res = self.job("advance", JOB, stage)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("review-adversarial.md", res.stderr)
            self.assertIn("resume", res.stderr)
            self.assertIn("respawn", res.stderr)
            self.assertIn("needs-human", res.stderr)
            self.assertEqual(self.job_bytes(), before)

    def test_missing_and_malformed_are_both_named(self):
        self.setup_round(code="oops\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        decision = (self.job_dir(JOB) / "decision.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("missing", decision)
        self.assertIn("malformed", decision)
        self.assertIn("adversarial", decision)
        self.assertIn("spec", decision.split("missing", 1)[1])
        self.assertIn("code", decision)


if __name__ == "__main__":
    unittest.main()
