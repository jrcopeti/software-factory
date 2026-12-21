import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.git_env import clean_env

REAL = Path(__file__).resolve().parents[1]
INSTALL = REAL / "install.sh"
FAKE_GIT = """#!/bin/bash
echo "$@" >> "$FAKE_LOG/git"
for last; do :; done
cp -R "$FAKE_STUB" "$last"
"""
STUB = """#!/usr/bin/env python3
import os, sys
with open(os.path.join(os.environ["FAKE_LOG"], "stub"), "w") as f:
    f.write("\\n".join(sys.argv[1:] + [os.getcwd()]))
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
"""


class InstallShTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin = self.tmp / "fakebin"
        self.bin.mkdir()
        git = self.bin / "git"
        git.write_text(FAKE_GIT)
        git.chmod(0o755)
        self.stub = self.tmp / "stub"
        (self.stub / "bin").mkdir(parents=True)
        (self.stub / "bin/software-factory").write_text(STUB)
        self.log = self.tmp / "log"
        self.log.mkdir()
        self.tmpdir = self.tmp / "tmpdir"
        self.tmpdir.mkdir()
        self.cwd = self.tmp / "cwd"
        self.cwd.mkdir()

    def run_sh(self, *args, env=None, path=None):
        e = clean_env(FAKE_LOG=str(self.log), FAKE_STUB=str(self.stub),
                      TMPDIR=str(self.tmpdir),
                      PATH=path or f"{self.bin}{os.pathsep}{os.environ['PATH']}")
        e.pop("SF_REF", None)
        e.update(env or {})
        return subprocess.run(["bash", str(INSTALL), *args], cwd=self.cwd, env=e,
                              capture_output=True, text=True)

    def stub_args(self):
        return (self.log / "stub").read_text().split("\n")

    def test_install_and_update_reach_stub(self):
        target = self.tmp / "t"
        for cmd in ("install", "update"):
            for extra in ([], ["--yes"]):
                r = self.run_sh(cmd, str(target), *extra)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.stub_args(), [cmd, str(target), *extra, str(self.cwd)])

    def test_ref(self):
        default = re.search(r'^DEFAULT_REF="([^"]+)"', INSTALL.read_text(), re.M).group(1)
        self.run_sh("install", "x")
        self.assertIn(f"--branch {default} ", (self.log / "git").read_text())
        (self.log / "git").unlink()
        self.run_sh("install", "x", env={"SF_REF": "v9.9.9"})
        self.assertIn("--branch v9.9.9 ", (self.log / "git").read_text())
        (self.log / "git").unlink()
        self.run_sh("install", "x", env={"SF_REF": ""})
        self.assertIn(f"--branch {default} ", (self.log / "git").read_text())

    def test_relative_target(self):
        r = self.run_sh("install", "rel dir", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.stub_args()[:3], ["install", str(self.cwd / "rel dir"), "--yes"])

    def test_flag_before_target(self):
        r = self.run_sh("install", "--yes", "rel")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.stub_args()[:3], ["install", "--yes", str(self.cwd / "rel")])

    def test_clone_removed_and_exit_code_passed(self):
        r = self.run_sh("install", "x")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(list(self.tmpdir.iterdir()), [])
        r = self.run_sh("install", "x", env={"STUB_EXIT": "7"})
        self.assertEqual(r.returncode, 7)
        self.assertEqual(list(self.tmpdir.iterdir()), [])

    def test_failing_clone_removed(self):
        (self.bin / "git").write_text("#!/bin/bash\nexit 5\n")
        r = self.run_sh("install", "x")
        self.assertEqual(r.returncode, 5)
        self.assertEqual(list(self.tmpdir.iterdir()), [])

    def test_missing_git(self):
        nogit = self.tmp / "nogit"
        nogit.mkdir()
        for tool in ("bash", "python3", "dirname"):
            found = shutil.which(tool)
            if found:
                (nogit / tool).symlink_to(found)
        r = self.run_sh("install", "x", path=str(nogit))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("git", r.stderr)
        self.assertEqual(list(self.tmpdir.iterdir()), [])

    def test_not_in_manifest(self):
        files = json.loads((REAL / "manifest.json").read_text())["files"]
        self.assertNotIn("install.sh", files)

    def test_syntax(self):
        subprocess.run(["bash", "-n", str(INSTALL)], check=True)


if __name__ == "__main__":
    unittest.main()
