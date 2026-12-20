"""Every test runs inside the tests package, whose import keeps GIT_DIR from reaching a real repo."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.run import ROOT, discover

LEAKY_TEST = "tests.test_dashboard.DashboardTest.test_worktree_gets_main_checkout_port"


class GitEnvTest(unittest.TestCase):
    maxDiff = None

    def test_every_discovered_test_is_in_the_tests_package(self):
        ids = [test.id() for test in discover()]
        self.assertTrue(ids)
        self.assertEqual([i for i in ids if not i.startswith("tests.")], [])

    def test_a_run_with_git_dir_set_leaves_that_repo_unchanged(self):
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
                    "worktrees": git("worktree", "list", "--porcelain")}

        before = state()
        subprocess.run([sys.executable, "-m", "unittest", LEAKY_TEST], cwd=ROOT,
                       env={**env, "GIT_DIR": str(repo / ".git")},
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        self.assertEqual(state(), before)


if __name__ == "__main__":
    unittest.main()
