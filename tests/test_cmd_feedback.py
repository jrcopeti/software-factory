"""Tests of the `job feedback` command."""

import os
import unittest
from datetime import datetime

from tests.stage_env import JOB, RouteEnv


class FeedbackRouteTest(RouteEnv):
    """`job feedback` brings a parked job back."""

    def test_a_blocked_build_comes_back_only_through_feedback(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human"])
        self.assert_unblocked_only_by_feedback(1)

    def test_a_review_at_the_limit_comes_back_only_through_feedback(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n", n=3)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human"])
        self.assert_unblocked_only_by_feedback(3)

    def test_feedback_before_a_second_park_does_not_unblock_it(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich grey?\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human", "build", "needs-human"])
        first, second = (datetime.fromisoformat(e["at"].replace("Z", "+00:00")).timestamp()
                         for e in self.events() if e["to"] == "needs-human")
        middle = (first + second) / 2
        os.utime(self.d / "feedback-1.md", (middle, middle))
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"job feedback {JOB}", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(len(self.events()), 3)
        self.ok("feedback", JOB, stdin="Dark slate.\n")
        self.assertEqual(self.job_state()["stage"], "build")

    def test_a_job_parked_before_events_needs_job_feedback(self):
        self.at("needs-human", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("feedback-1.md", "# Feedback 1\n\nnewer than decision.md\n")
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"use `job feedback {JOB}`", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertFalse((self.d / "events.jsonl").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual(self.stages(), ["build"])

    def test_feedback_on_an_escalated_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_feedback_on_an_approved_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_approved_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_escalated_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_a_feedback_whose_save_is_refused_renames_nothing(self):
        self.at("approved", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.refuse_feedback_on_save()
        self.assertEqual((self.d / "decision.md").read_text(), "APPROVE\n\nFine.\n")
        self.assertFalse((self.d / "decision-1.md").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual((self.d / "decision-1.md").read_text(), "APPROVE\n\nFine.\n")
        self.assertFalse((self.d / "decision.md").exists())

    def test_a_refused_feedback_leaves_the_conflict_path_working(self):
        self.set_config(conflicts={"small_lines": 20, "model": "resolver-model"})
        self.at("approved", pr=5)
        sc = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20}
        self.write_job(**{**self.job_state(), "small_conflict": sc})
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.refuse_feedback_on_save()
        state = self.job_state()
        state["small_conflict"]["checked"] = self.head()  # what resolve-check records before it advances
        self.write_job(**state)
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["stage"], "gate")


if __name__ == "__main__":
    unittest.main()
