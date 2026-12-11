"""job create's brain snapshot and job brain-add, on a fake brain (a clone of a bare fake remote) under a temporary HOME."""

import json
import os
import shutil
import unittest

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode-to"


class SnapshotTest(Env):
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

    def snap(self):
        return self.job_dir(JOB) / "brain"

    def create(self):
        res = self.job("create", "1")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertEqual(JOB, res.stdout.strip())
        return res

    def files(self):
        return sorted(p.relative_to(self.snap()).as_posix() for p in self.snap().rglob("*") if p.is_file())

    def brain_state(self):
        return self.git("status", "--porcelain", cwd=self.brain), self.head()

    def test_create_copies_rules_index_and_commit(self):
        res = self.create()
        self.assertEqual("", res.stderr)
        self.assertEqual(["commit", "guidelines/style.md", "guidelines/tests.md", "index.md", "taste.md"], self.files())
        self.assertEqual("guidelines/tests.md\n", (self.snap() / "guidelines" / "tests.md").read_text())
        self.assertEqual(self.head() + "\n", (self.snap() / "commit").read_text())

    def test_symlinked_rules_files_are_skipped_with_a_warning(self):
        os.symlink(self.brain / "notes" / "x.md", self.brain / "guidelines" / "link.md")
        os.symlink(self.outside, self.brain / "guidelines" / "out.md")
        res = self.create()
        self.assertIn("guidelines/link.md", res.stderr)
        self.assertIn("guidelines/out.md", res.stderr)
        self.assertEqual(["commit", "guidelines/style.md", "guidelines/tests.md", "index.md", "taste.md"], self.files())

    def test_a_glob_with_no_match_warns_and_is_skipped(self):
        self.set_brain("~/mybrain", rules=["taste.md", "nope/*.md"])
        res = self.create()
        self.assertIn("nope/*.md", res.stderr)
        self.assertEqual(["commit", "index.md", "taste.md"], self.files())

    def test_no_brain_writes_nothing(self):
        for brain in ("absent", None):
            with self.subTest(brain=brain):
                if brain is None:
                    self.set_brain(None)
                else:
                    path = self.repo / "factory" / "config.json"
                    config = json.loads(path.read_text())
                    config.pop("brain", None)
                    path.write_text(json.dumps(config))
                self.create()
                self.assertFalse(self.snap().exists())
                res = self.job("brain-add", JOB, "notes/x.md")
                self.assertNotEqual(0, res.returncode)
                self.assertIn("no brain", res.stderr)
                self.assertFalse(self.snap().exists())
                shutil.rmtree(self.job_dir(JOB))

    def test_a_non_git_or_missing_brain_warns_and_still_creates_the_job(self):
        (self.tmp / "plain").mkdir()
        for path in ("~/plain", "~/absent"):
            self.set_brain(path)
            res = self.job("create", "1")
            self.assertEqual(0, res.returncode, res.stderr)
            self.assertIn("warn brain", res.stderr)
            self.assertEqual(JOB, res.stdout.strip())
            self.assertFalse(self.snap().exists())
            shutil.rmtree(self.job_dir(JOB))

    def test_an_unreadable_rules_file_warns_and_leaves_no_snapshot(self):
        locked = self.brain / "guidelines" / "tests.md"
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o644)
        res = self.job("create", "1")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("warn brain", res.stderr)
        self.assertFalse(self.snap().exists())

    def test_brain_add_copies_and_records_the_commit(self):
        self.create()
        first = self.head()
        self.write("notes/z.md", "z\n")
        self.commit("second")
        res = self.job("brain-add", "1", "notes/x.md")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertEqual("notes/x.md\n", (self.snap() / "notes" / "x.md").read_text())
        added = json.loads((self.snap() / "added.json").read_text())
        self.assertEqual({"notes/x.md": self.head()}, added)
        self.assertNotEqual(first, added["notes/x.md"])
        self.assertEqual(first + "\n", (self.snap() / "commit").read_text())
        # an absolute path inside the brain is its relative form
        self.assertEqual(0, self.job("brain-add", JOB, str(self.brain / "notes" / "y.md")).returncode)
        self.assertEqual(["notes/x.md", "notes/y.md"], sorted(json.loads((self.snap() / "added.json").read_text())))

    def test_brain_add_refusals_copy_and_record_nothing(self):
        self.set_brain("~/mybrain", max_context=2)
        self.create()
        self.assertEqual(0, self.job("brain-add", JOB, "notes/x.md").returncode)
        (self.brain / "notes" / "sub").mkdir()
        os.symlink(self.brain / "notes" / "y.md", self.brain / "notes" / "link.md")
        os.symlink(self.outside, self.brain / "notes" / "out.md")
        os.symlink(self.brain / "guidelines", self.brain / "notes" / "dir")
        self.write("notes/sub/deep.md", "deep\n")
        self.assertEqual(0, self.job("brain-add", JOB, "notes/y.md").returncode)  # now at the limit
        added = (self.snap() / "added.json").read_text()
        files = self.files()
        for path in ("../outside.md", "notes/../../outside.md", str(self.outside), "notes/link.md", "notes/out.md",
                     "notes/dir/tests.md", "taste.md", "guidelines/tests.md", "notes/sub/deep.md", "notes/absent.md",
                     "notes/sub", "notes/z.md"):
            with self.subTest(path=path):
                res = self.job("brain-add", JOB, path)
                self.assertNotEqual(0, res.returncode)
                self.assertTrue(res.stderr.strip())
                self.assertEqual(files, self.files())
                self.assertEqual(added, (self.snap() / "added.json").read_text())
        # the third distinct allowed file is over the limit; re-adding one is not
        self.write("notes/w.md", "w\n")
        self.commit("third")
        res = self.job("brain-add", JOB, "notes/w.md")
        self.assertNotEqual(0, res.returncode)
        self.assertIn("max_context", res.stderr)
        self.assertEqual(files, self.files())
        self.assertEqual(added, (self.snap() / "added.json").read_text())
        self.assertEqual(0, self.job("brain-add", JOB, "notes/x.md").returncode)
        self.assertEqual(["notes/x.md", "notes/y.md"], sorted(json.loads((self.snap() / "added.json").read_text())))

    def test_the_brain_is_never_written(self):
        before = self.brain_state()
        self.create()
        self.job("brain-add", JOB, "notes/x.md")
        self.assertEqual(before, self.brain_state())


if __name__ == "__main__":
    unittest.main()
