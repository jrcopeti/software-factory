"""`job pr-body`: posts pr-body.md only after the leak, gitleaks and private-values checks pass."""

import json
import shlex
import shutil
import stat
import subprocess

from tests.harness import SOURCE, shared_gh
from tests.leak_env import LeakBase

JOB = "001-add-dark-mode"
BODY = "## Summary\n\nDark mode.\n\nFollow-up: add a toggle.\n\nCloses #1\n"


class PrBodyTest(LeakBase):
    def setUp(self):
        super().setUp()
        self.config_path = self.repo / "factory" / "config.json"
        config = json.loads(self.config_path.read_text())
        config.pop("brain")
        self.config_path.write_text(json.dumps(config))
        self.fake_gitleaks(0)
        hooks = self.repo / ".githooks"
        shutil.copy2(SOURCE / ".githooks" / "private-values", hooks / "private-values")
        self.write_job(JOB, stage="approved", pr=7, issue=1)
        self.write_body(BODY)
        self.temp_root = self.tmp / "temp-root"
        self.temp_root.mkdir()
        self.env["TMPDIR"] = str(self.temp_root)
        # The command removes its body file once gh returns, so keep a copy of what gh got.
        self.captured = self.tmp / "posted.md"
        gh = self.tmp / "fakebin" / "gh"
        gh.unlink()
        gh.write_text(f'#!/bin/sh\nif [ "$1 $2" = "pr edit" ]; then cp "$5" {shlex.quote(str(self.captured))}; fi\n'
                      f'exec {shlex.quote(str(shared_gh()))} "$@"\n')
        gh.chmod(0o755)

    def fake_gitleaks(self, code):
        path = self.tmp / "fakebin" / "gitleaks"
        path.write_text(f"#!/bin/sh\necho 'gitleaks says no' >&2\nexit {code}\n")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def write_body(self, text):
        (self.job_dir(JOB) / "pr-body.md").write_text(text)

    def edits(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "edit"]]

    def assert_refused(self, res, *words):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertEqual(self.edits(), [])
        for word in words:
            self.assertIn(word, res.stderr)

    def posted(self):
        (call,) = self.edits()
        self.assertEqual(call[:4], ["pr", "edit", "7", "--body-file"])
        self.assertEqual(len(call), 5)
        return call[4], self.captured.read_text()

    def folder_md_files(self):
        return sorted(p.name for p in self.job_dir(JOB).glob("*.md"))

    def test_clean_body_is_posted_from_a_file(self):
        res = self.job("pr-body", "1")
        self.assertEqual(res.returncode, 0, res.stderr)
        path, text = self.posted()
        self.assertEqual(text, BODY)
        self.assertEqual(text.count("Closes #1"), 1)
        for call in self.gh_calls():
            self.assertNotIn("Dark mode", " ".join(call))
        self.assertIn("body updated", res.stdout)

    def test_missing_closes_is_appended_and_text_kept(self):
        self.write_body("Summary.\n\nFollow-up: file an issue.\n")
        self.assertEqual(self.job("pr-body", JOB).returncode, 0)
        text = self.posted()[1]
        self.assertTrue(text.startswith("Summary.\n\nFollow-up: file an issue.\n"))
        self.assertTrue(text.rstrip().endswith("Closes #1"))

    def test_closes_of_another_issue_does_not_count(self):
        self.write_body("Closes #10\n")
        self.assertEqual(self.job("pr-body", "1").returncode, 0)
        text = self.posted()[1]
        self.assertIn("Closes #10", text)
        self.assertTrue(text.rstrip().endswith("Closes #1"))

    def test_post_leaves_only_pr_body_md(self):
        res = self.job("pr-body", "1")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.posted()
        self.assertEqual(self.folder_md_files(), ["pr-body.md"])
        self.assertEqual(self.captured.read_bytes(), (self.job_dir(JOB) / "pr-body.md").read_bytes())

    def test_refused_post_leaves_no_temporary_copy(self):
        self.set_brain("~/mybrain")
        self.write_body(f"Closes #1\n\n{self.secret}\n")
        self.assert_refused(self.job("pr-body", "1"), "nothing was posted")
        self.assertEqual(list(self.temp_root.iterdir()), [])
        self.assertEqual(self.folder_md_files(), ["pr-body.md"])

    def test_brain_leak_blocks(self):
        self.set_brain("~/mybrain")
        self.write_body(f"Closes #1\n\n{self.secret}\n")
        res = self.job("pr-body", "1")
        self.assert_refused(res, "notes/idea.md", "nothing was posted")

    def test_gitleaks_hit_blocks(self):
        self.fake_gitleaks(1)
        self.assert_refused(self.job("pr-body", "1"), "gitleaks", "nothing was posted")

    def test_gitleaks_that_cannot_run_blocks(self):
        self.fake_gitleaks(126)
        self.assert_refused(self.job("pr-body", "1"), "gitleaks")

    def test_private_value_blocks(self):
        info = self.repo / ".git" / "info"
        info.mkdir(exist_ok=True)
        (info / "private-values").write_text("secret-repo\n")
        self.write_body("Closes #1\n\nSee secret-repo.\n")
        self.assert_refused(self.job("pr-body", "1"), "private-values")

    def test_scissors_line_blocks(self):
        self.write_body("Closes #1\n\n# " + "-" * 24 + " >8 " + "-" * 24 + "\nmore\n")
        self.assert_refused(self.job("pr-body", "1"), "scissors")

    def test_gitleaks_allow_marker_blocks(self):
        self.write_body("Closes #1\n\nkey gitleaks:allow\n")
        self.assert_refused(self.job("pr-body", "1"), "gitleaks:allow")

    def test_closes_inside_prose_does_not_count(self):
        self.write_body("This discloses #1 only.\n")
        self.assertEqual(self.job("pr-body", "1").returncode, 0)
        self.assertTrue(self.posted()[1].rstrip().endswith("\n\nCloses #1"))

    def test_missing_private_values_script_blocks(self):
        (self.repo / ".githooks" / "private-values").unlink()
        self.assert_refused(self.job("pr-body", "1"), "private-values")

    def test_bad_inputs_are_refused(self):
        (self.job_dir(JOB) / "pr-body.md").unlink()
        self.assert_refused(self.job("pr-body", "1"))
        self.write_body(" \n\n")
        self.assert_refused(self.job("pr-body", "1"), "empty")
        self.write_body(BODY)
        self.write_job(JOB, stage="approved", pr=None, issue=1)
        self.assert_refused(self.job("pr-body", "1"), "no PR")
        self.write_job(JOB, stage="review", pr=7, issue=1)
        self.assert_refused(self.job("pr-body", "1"), "review")

    def test_needs_human_is_accepted(self):
        self.write_job(JOB, stage="needs-human", pr=7, issue=1)
        self.assertEqual(self.job("pr-body", "1").returncode, 0)

    def test_job_state_is_untouched(self):
        before = self.job_bytes(JOB)
        self.assertEqual(self.job("pr-body", "1").returncode, 0)
        self.assertEqual(self.job_bytes(JOB), before)
        for call in self.gh_calls():
            self.assertNotIn(call[:2], (["issue", "edit"], ["pr", "comment"]))

    def test_usage_lists_the_command(self):
        res = subprocess.run(["python3", str(SOURCE / "factory" / "bin" / "job"), "--help"],
                             capture_output=True, text=True)
        self.assertIn("job pr-body <job>", res.stdout)
