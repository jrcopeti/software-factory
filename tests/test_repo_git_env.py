"""Every test runs inside the tests package, whose import keeps GIT_DIR from reaching a real repo."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.git_env import clean_env
from tests.run import ROOT, discover


class GitEnvTest(unittest.TestCase):
    maxDiff = None

    def test_every_discovered_test_is_in_the_tests_package(self):
        ids = [test.id() for test in discover()]
        self.assertTrue(ids)
        self.assertEqual([i for i in ids if not i.startswith("tests.")], [])

    def test_clean_env_drops_git_dir_and_git_common_dir_and_leaves_os_environ_alone(self):
        with mock.patch.dict(os.environ, {"GIT_DIR": "/x", "GIT_COMMON_DIR": "/y"}):
            env = clean_env(FOO="1")
            self.assertEqual(env["FOO"], "1")
            self.assertNotIn("GIT_DIR", env)
            self.assertNotIn("GIT_COMMON_DIR", env)
            self.assertEqual((os.environ["GIT_DIR"], os.environ["GIT_COMMON_DIR"]), ("/x", "/y"))
            self.assertNotIn("FOO", os.environ)

    def test_a_run_with_git_dir_or_git_common_dir_set_leaves_that_repo_unchanged(self):
        tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "gitconfig").write_text(
            "[user]\n\tname = Test\n[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n")
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(tmp),
            "GIT_CONFIG_GLOBAL": str(tmp / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        repo = tmp / "repo"
        repo.mkdir()

        def git(*args):
            return subprocess.run(["git", "-C", str(repo), *args], env=env, check=True,
                                  capture_output=True, text=True).stdout

        git("init", "-q")
        git("-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "init")

        def state():
            return {"HEAD": git("rev-parse", "HEAD"), "branches": git("for-each-ref", "refs/heads"),
                    "worktrees": git("worktree", "list", "--porcelain"),
                    # a GIT_COMMON_DIR leak writes its commit here but keeps the ref in the child's own .git
                    "objects": git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)")}

        before = state()
        for name in ("GIT_DIR", "GIT_COMMON_DIR"):
            with self.subTest(name):
                res = subprocess.run([sys.executable, "-m", "unittest", "tests.git_leak_fixture"], cwd=ROOT,
                                     env={**env, name: str(repo / ".git")},
                                     stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
                self.assertIn("Ran 1 test", res.stderr)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(state(), before)


if __name__ == "__main__":
    unittest.main()
