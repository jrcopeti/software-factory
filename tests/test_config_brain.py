"""job create's brain pin, job brain-add and job advance's drift warning, on a fake brain (a clone of a bare fake remote) under a temporary HOME."""

import json
import os
import shutil
import unittest

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode-to"


class PinTest(Env):
    def setUp(self):
        super().setUp()
        self.remote = self.tmp / "brain-remote.git"
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        self.run_cmd(["git", "init", "-q", "--bare", self.remote], cwd=self.tmp)
        self.run_cmd(["git", "clone", "-q", self.remote, self.brain], cwd=self.tmp)
        for name in ("taste.md", "index.md", "guidelines/tests.md", "guidelines/style.md", "notes/x.md", "notes/y.md"):
            self.write(name, f"{name}\n")
        self.outside = self.tmp / "outside.md"
        self.outside.write_text("secret\n")
        self.commit("first")
        self.add_issue(1, "Add dark mode to the app")
        self.set_brain("~/mybrain")

    def write(self, name, text):
        path = self.brain / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        self.git("add", ".", cwd=self.brain)
        self.git("commit", "-q", "-m", message, cwd=self.brain)

    def set_brain(self, path, **changes):
        block = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        block.update(path=path, **changes)
        self.set_config(brain=block)

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.brain)

    def create(self):
        res = self.job("create", "1")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertEqual(JOB, res.stdout.strip())
        return res

    def pin(self):
        return json.loads((self.job_dir(JOB) / "job.json").read_text()).get("brain")

    def job_files(self):
        return sorted(p.name for p in self.job_dir(JOB).rglob("*") if p.is_file() and p.name != ".lock")

    def brain_state(self):
        return self.git("status", "--porcelain", cwd=self.brain), self.head()

    def test_create_records_the_pin_and_copies_nothing(self):
        res = self.create()
        self.assertEqual("", res.stderr)
        self.assertFalse((self.job_dir(JOB) / "brain").exists())
        self.assertEqual({"commit": self.head(), "files": ["taste.md", "guidelines/style.md", "guidelines/tests.md", "index.md"],
                          "added": []}, self.pin())

    def test_symlinked_rules_files_are_skipped_with_a_warning(self):
        os.symlink(self.brain / "notes" / "x.md", self.brain / "guidelines" / "link.md")
        os.symlink(self.outside, self.brain / "guidelines" / "out.md")
        res = self.create()
        self.assertIn("guidelines/link.md", res.stderr)
        self.assertIn("guidelines/out.md", res.stderr)
        self.assertEqual(["taste.md", "guidelines/style.md", "guidelines/tests.md", "index.md"], self.pin()["files"])

    def test_a_glob_with_no_match_warns_and_is_skipped(self):
        self.set_brain("~/mybrain", rules=["taste.md", "nope/*.md"])
        res = self.create()
        self.assertIn("nope/*.md", res.stderr)
        self.assertEqual(["taste.md", "index.md"], self.pin()["files"])

    def test_no_brain_writes_no_brain_key(self):
        for brain in ("absent", None):
            with self.subTest(brain=brain):
                if brain is None:
                    self.set_brain(None)
                else:
                    path = self.repo / "factory" / "config.json"
                    config = json.loads(path.read_text())
                    config.pop("brain", None)
                    path.write_text(json.dumps(config))
                res = self.create()
                self.assertEqual("", res.stderr)
                self.assertNotIn("brain", json.loads((self.job_dir(JOB) / "job.json").read_text()))
                self.assertFalse((self.job_dir(JOB) / "brain").exists())
                res = self.job("brain-add", JOB, "notes/x.md")
                self.assertNotEqual(0, res.returncode)
                self.assertIn("no brain", res.stderr)
                shutil.rmtree(self.job_dir(JOB))

    def test_a_non_git_or_missing_brain_warns_and_still_creates_the_job(self):
        (self.tmp / "plain").mkdir()
        for path in ("~/plain", "~/absent"):
            self.set_brain(path)
            res = self.job("create", "1")
            self.assertEqual(0, res.returncode, res.stderr)
            self.assertIn("warn brain", res.stderr)
            self.assertNotIn("Traceback", res.stderr)
            self.assertEqual(JOB, res.stdout.strip())
            self.assertIsNone(self.pin())
            shutil.rmtree(self.job_dir(JOB))

    def test_an_unreadable_rules_file_warns_and_writes_no_pin(self):
        locked = self.brain / "guidelines" / "tests.md"
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o644)
        res = self.job("create", "1")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("warn brain", res.stderr)
        self.assertIsNone(self.pin())

    def test_brain_add_records_under_the_same_pin(self):
        self.create()
        first = self.head()
        self.write("notes/z.md", "z\n")
        self.commit("second")
        res = self.job("brain-add", "1", "notes/x.md")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertIn(first[:12], res.stdout)
        self.assertEqual(["notes/x.md"], self.pin()["added"])
        self.assertEqual(first, self.pin()["commit"])
        self.assertFalse((self.job_dir(JOB) / "brain").exists())
        self.assertEqual(["issue.md", "job.json"], self.job_files())
        # an absolute path inside the brain is its relative form
        self.assertEqual(0, self.job("brain-add", JOB, str(self.brain / "notes" / "y.md")).returncode)
        self.assertEqual(["notes/x.md", "notes/y.md"], self.pin()["added"])

    def test_brain_add_refusals_record_nothing(self):
        self.set_brain("~/mybrain", max_context=2)
        self.create()
        self.assertEqual(0, self.job("brain-add", JOB, "notes/x.md").returncode)
        (self.brain / "notes" / "sub").mkdir()
        os.symlink(self.brain / "notes" / "y.md", self.brain / "notes" / "link.md")
        os.symlink(self.outside, self.brain / "notes" / "out.md")
        os.symlink(self.brain / "guidelines", self.brain / "notes" / "dir")
        self.write("notes/sub/deep.md", "deep\n")
        self.write("notes/w.md", "w\n")
        self.assertEqual(0, self.job("brain-add", JOB, "notes/y.md").returncode)  # now at the limit
        before = self.job_bytes(JOB)
        for path in ("../outside.md", "notes/../../outside.md", str(self.outside), "notes/link.md", "notes/out.md",
                     "notes/dir/tests.md", "taste.md", "guidelines/tests.md", "notes/sub/deep.md", "notes/absent.md",
                     "notes/sub", "notes/w.md"):
            with self.subTest(path=path):
                res = self.job("brain-add", JOB, path)
                self.assertNotEqual(0, res.returncode)
                self.assertTrue(res.stderr.strip())
                self.assertEqual(before, self.job_bytes(JOB))
        self.assertIn("max_context", self.job("brain-add", JOB, "notes/w.md").stderr)
        # re-adding one is not over the limit and adds no duplicate
        self.assertEqual(0, self.job("brain-add", JOB, "notes/x.md").returncode)
        self.assertEqual(before, self.job_bytes(JOB))

    def test_brain_add_refuses_a_job_with_no_brain_key(self):
        self.write_job(JOB)
        before = self.job_bytes(JOB)
        res = self.job("brain-add", JOB, "notes/x.md")
        self.assertNotEqual(0, res.returncode)
        self.assertTrue(res.stderr.strip())
        self.assertEqual(before, self.job_bytes(JOB))

    def test_the_brain_is_never_written(self):
        before = self.brain_state()
        self.create()
        self.job("brain-add", JOB, "notes/x.md")
        self.job("advance", JOB, "build")
        self.assertEqual(before, self.brain_state())

    def advance(self):
        return self.job("advance", JOB, "build")  # intake to build is illegal, the same with and without drift

    def test_advance_warns_when_the_brain_moved_or_has_tracked_changes(self):
        self.create()
        quiet = self.advance()
        self.assertNotEqual(0, quiet.returncode)
        self.assertNotIn("warn brain", quiet.stderr)
        (self.brain / "scratch.txt").write_text("x")  # untracked
        self.assertNotIn("warn brain", self.advance().stderr)
        (self.brain / "taste.md").write_text("edited\n")
        res = self.advance()
        self.assertEqual(quiet.returncode, res.returncode)
        self.assertIn("warn brain", res.stderr)
        self.assertIn("the brain has uncommitted changes to tracked files; only the spec-writer reads the live brain",
                      res.stderr)
        self.commit("second")
        res = self.advance()
        self.assertEqual(quiet.returncode, res.returncode)
        self.assertIn("warn brain", res.stderr)
        self.assertIn(f"the brain is at {self.head()[:7]}, not the job's pin {self.pin()['commit'][:7]}; "
                      "only the spec-writer reads the live brain", res.stderr)

    def test_advance_warns_once_for_an_unreadable_brain_and_never_for_none(self):
        self.create()
        self.set_brain("~/absent")
        self.assertEqual(1, self.advance().stderr.count("warn brain"))
        self.set_brain(None)
        self.assertNotIn("warn brain", self.advance().stderr)


if __name__ == "__main__":
    unittest.main()
