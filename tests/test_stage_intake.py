"""Tests of the intake stage of `job next` and `job advance`."""

import unittest

from tests.harness import Env
from tests.leak_env import LeakBase
from tests.stage_env import BRANCH, JOB, ROUTED, NextEnv, RouteEnv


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


class BranchNameTest(Env):
    def accepted_job(self, **intake):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(agents=ROUTED)
        self.write_intake(**intake)

    def test_invalid_type_is_refused(self):
        self.accepted_job(type="wip")
        before = self.job_bytes()
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("TYPE: wip", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_slug_is_first_four_lowercase_words(self):
        self.add_issue(1, "Fix: the  Login-Page, again!")
        self.write_job(title="Fix: the  Login-Page, again!", agents=ROUTED)
        self.write_intake(type="fix")
        res = self.job("advance", JOB, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["branch"], "fix/issue-1-fix-the-login-page")

    def test_a_prefixed_title_gives_the_lowercase_step_name(self):
        self.add_issue(1, "PRW-23-One decision file per round")
        self.write_job(title="PRW-23-One decision file per round", agents=ROUTED)
        self.write_intake(type="feat")
        res = self.job("advance", JOB, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["branch"], "feat/issue-1-prw-23-one-decision-file")

    def test_leftover_local_branch_is_refused(self):
        self.accepted_job()
        self.git("branch", BRANCH)
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already exists", res.stderr)
        self.assertEqual(self.job_state()["stage"], "intake")

    def test_leftover_origin_branch_is_refused(self):
        self.accepted_job()
        self.git("push", "-q", "origin", f"main:refs/heads/{BRANCH}")
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already exists", res.stderr)
        self.assertEqual(self.job_state()["stage"], "intake")


class CommentLeakTest(LeakBase):
    def intake(self, text):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        path = self.job_dir(JOB) / "intake.md"
        path.write_text(path.read_text() + f"\n{text}\n")
        return self.job("advance", JOB, "needs-info")

    def posts(self):
        return [c for c in self.gh_calls() if c[:2] == ["issue", "comment"]]

    def test_unmatched_brain_file_posts(self):
        words = [f"delta{i}" for i in range(self.n)]
        self.add_brain_file("README.md", words)
        res = self.intake("Copied: " + " ".join(words))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))

    def test_leak_posts_nothing(self):
        res = self.intake(f"Copied: {self.secret}")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("notes/idea.md", res.stderr)
        self.assertEqual([], self.posts())

    def test_a_copy_with_punctuation_or_markdown_posts_nothing(self):
        for name, text in self.copies().items():
            with self.subTest(name):
                res = self.intake(text)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("notes/idea.md", res.stderr)
                self.assertEqual([], self.posts())

    def test_known_limits_post(self):
        for count, (name, text) in enumerate(self.missed_copies().items(), 1):
            with self.subTest(name):
                res = self.intake(text)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(count, len(self.posts()))

    def test_clean_comment_posts(self):
        res = self.intake("Nothing private here.")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))

    def test_no_brain_posts(self):
        self.set_brain(None)
        res = self.intake(f"Copied: {self.secret}")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(1, len(self.posts()))


if __name__ == "__main__":
    unittest.main()
