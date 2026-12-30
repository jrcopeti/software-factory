"""`job open-pr`: opens a job's draft PR only after its title and body pass the checks."""

import sys
import unittest

from tests.leak_env import BRANCH, JOB, LeakBase

BODY = "Closes #1\n\n- Dark mode.\n"
TITLE = "Add dark mode"


class OpenPrTest(LeakBase):
    def setUp(self):
        super().setUp()
        self.set_scanners()
        self.write_job(JOB, stage="build", round=1, branch=BRANCH)
        self.body = self.tmp / "body.md"
        self.body.write_text(BODY)

    def open_pr(self, title=TITLE, body=None):
        if body is not None:
            self.body.write_text(body)
        return self.job("open-pr", JOB, "--title", title, "--body-file", self.body)

    def creates(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "create"]]

    def assert_refused(self, res, *words):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertEqual(self.creates(), [])
        self.assertNotIn("Traceback", res.stderr)
        for word in words:
            self.assertIn(word, res.stderr)

    def test_a_clean_call_opens_a_draft_and_prints_its_url(self):
        before = self.job_bytes(JOB)
        res = self.open_pr()
        self.assertEqual((res.returncode, res.stdout), (0, "https://example.invalid/pull/1\n"), res.stderr)
        self.assertEqual(self.creates(), [["pr", "create", "--draft", "--base", "main", "--head", BRANCH,
                                           f"--title={TITLE}", f"--body={BODY}"]])
        self.assertEqual(self.job_bytes(JOB), before)

    def test_a_missing_closes_is_added(self):
        self.assertEqual(self.open_pr(body="See #1.\n").returncode, 0)
        self.assertEqual(self.creates()[0][-1], "--body=See #1.\n\nCloses #1\n")

    def test_a_copy_in_the_body_opens_nothing(self):
        self.assert_refused(self.open_pr(body=f"{BODY}\n{self.secret}\n"), "PR body", "notes/idea.md")

    def test_a_copy_in_the_title_opens_nothing(self):
        self.assert_refused(self.open_pr(title=self.secret), "PR title", "notes/idea.md")

    def test_a_gitleaks_refusal_opens_nothing(self):
        self.set_scanners(gitleaks=1)
        self.assert_refused(self.open_pr(), "gitleaks refused the PR title")

    def test_gitleaks_gets_the_repos_config_when_there_is_one(self):
        self.set_scanners(gitleaks=1)
        config = self.repo / ".gitleaks.toml"
        self.assertNotIn("--config", self.open_pr().stderr)
        config.write_text("")
        self.assertIn(f"--config {config}", self.open_pr().stderr)

    def test_a_private_value_opens_nothing(self):
        self.set_private_value("secret-repo")
        self.assert_refused(self.open_pr(title="Use secret-repo"), "private-values check refused the PR title")
        self.assert_refused(self.open_pr(body="See secret-repo.\n"), "private-values check refused the PR body")

    def test_text_that_hides_from_a_scanner_opens_nothing(self):
        self.assert_refused(self.open_pr(title="Key gitleaks:allow"), "the PR title has a gitleaks:allow marker")
        self.assert_refused(self.open_pr(body="# " + "-" * 24 + " >8 " + "-" * 24 + "\nmore\n"),
                            "the PR body has a scissors line")

    def test_a_missing_scanner_opens_nothing(self):
        (self.repo / ".githooks" / "private-values").unlink()
        self.assert_refused(self.open_pr(), "could not run")

    def test_a_second_call_names_the_open_pr(self):
        self.assertEqual(self.open_pr().returncode, 0)
        res = self.open_pr()
        self.assertEqual(res.returncode, 1)
        self.assertIn("#1 https://example.invalid/pull/1", res.stderr)
        self.assertEqual(len(self.creates()), 1)

    def test_a_relative_body_file_is_read_from_the_callers_folder(self):
        folder = self.tmp / "elsewhere"
        folder.mkdir()
        (folder / "text.md").write_text(BODY)
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "job", "open-pr", JOB,
                            "--title", TITLE, "--body-file", "text.md"], cwd=folder)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.creates()[0][-1], f"--body={BODY}")

    def test_a_body_file_that_cannot_be_read_opens_nothing(self):
        self.body.write_bytes(b"\xff\xfe")
        self.assert_refused(self.open_pr(), "not UTF-8")
        self.body.unlink()
        self.assert_refused(self.open_pr(), "can't be read")

    def test_a_job_with_no_branch_opens_nothing(self):
        self.write_job(JOB, stage="spec", branch=None)
        self.assert_refused(self.open_pr(), "no branch")

    def test_other_argument_forms_are_refused(self):
        for args in ((JOB, "--body-file", self.body, "--title", TITLE), (JOB, "--title", TITLE, "--body", self.body),
                     (JOB, "--title", TITLE), (JOB, "--title", TITLE, "--body-file", self.body, "x")):
            with self.subTest(args=args):
                self.assert_refused(self.job("open-pr", *args), "bad arguments")


if __name__ == "__main__":
    unittest.main()
