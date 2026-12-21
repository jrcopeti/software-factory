"""Runs git with the inherited environment, so a leaked GIT_DIR or GIT_COMMON_DIR reaches that repo.

tests/test_repo_git_env.py runs it in a child; discovery skips it because its name doesn't start with test_.
"""

import shutil
import subprocess
import tempfile
import unittest


class GitLeakFixture(unittest.TestCase):
    def test_git_init_commit_and_branch_in_a_temp_folder(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        subprocess.run(["git", "init"], cwd=tmp, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        "commit", "--allow-empty", "-m", "leak"], cwd=tmp, check=True, capture_output=True)
        subprocess.run(["git", "branch"], cwd=tmp, check=True, capture_output=True)
