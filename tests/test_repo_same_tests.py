"""tests/same_tests.py: runs the script in a temporary git repo, the way a step's check runs it."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

from tests.git_env import clean_env

SOURCE = Path(__file__).resolve().parents[1]

A = """
    import unittest

    class AlphaTest(unittest.TestCase):
        def test_one(self):
            self.assertEqual(1, 1)

        def test_two(self):
            # a comment

            self.assertEqual(2, 2)
"""
B = """
    import unittest

    class BetaTest(unittest.TestCase):
        def test_three(self):
            self.assertEqual(3, 3)
"""


class SameTestsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="factory-test-same-tests-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "tests").mkdir()
        shutil.copy2(SOURCE / "tests" / "same_tests.py", self.tmp / "tests" / "same_tests.py")
        self.env = clean_env(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
                             GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                             GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")

    def write(self, name, text):
        (self.tmp / "tests" / name).write_text(dedent(text).lstrip())

    def commit(self, **files):
        for name, text in files.items():
            self.write(f"{name}.py", text)
        subprocess.run("git init -q && git add -A && git -c commit.gpgsign=false commit -q -m base",
                       shell=True, cwd=self.tmp, env=self.env, check=True)

    def run_script(self, *args):
        res = subprocess.run([sys.executable, "tests/same_tests.py", *args], cwd=self.tmp, env=self.env,
                             stdin=subprocess.DEVNULL, capture_output=True, text=True)
        return res.returncode, res.stdout.splitlines(), res.stderr

    def test_an_unchanged_tree_prints_nothing(self):
        self.commit(test_a=A, test_b=B)
        self.assertEqual((0, [], ""), self.run_script("HEAD"))

    def test_a_renamed_method_is_missing_and_new(self):
        self.commit(test_a=A)
        self.write("test_a.py", A.replace("test_one", "test_uno"))
        code, lines, _ = self.run_script("HEAD")
        self.assertEqual(1, code)
        self.assertEqual(["missing test_one (test_a.py, AlphaTest)", "new test_uno (test_a.py, AlphaTest)"], lines)

    def test_a_changed_body_is_changed(self):
        self.commit(test_a=A)
        self.write("test_a.py", A.replace("assertEqual(1, 1)", "assertEqual(1, 2)"))
        code, lines, _ = self.run_script("HEAD")
        self.assertEqual(1, code)
        self.assertEqual(["changed test_one (test_a.py, AlphaTest)"], lines)

    def test_a_deleted_file_is_missing(self):
        self.commit(test_a=A, test_b=B)
        (self.tmp / "tests" / "test_b.py").unlink()
        code, lines, _ = self.run_script("HEAD")
        self.assertEqual(1, code)
        self.assertEqual(["missing test_three (test_b.py, BetaTest)"], lines)

    def test_a_method_moved_to_another_file_and_class_is_the_same(self):
        self.commit(test_a=A, test_b=B)
        self.write("test_a.py", A.replace("""
        def test_one(self):
            self.assertEqual(1, 1)
""", ""))
        self.write("test_b.py", B + "\n    class GammaTest(unittest.TestCase):\n        def test_one(self):\n"
                                    "            self.assertEqual(1, 1)\n")
        self.assertEqual((0, [], ""), self.run_script("HEAD"))

    def test_a_changed_comment_and_blank_line_are_the_same(self):
        self.commit(test_a=A)
        self.write("test_a.py", A.replace("# a comment\n\n", "# another comment\n"))
        self.assertEqual((0, [], ""), self.run_script("HEAD"))

    def test_names_ignores_a_changed_body(self):
        self.commit(test_a=A)
        self.write("test_a.py", A.replace("assertEqual(1, 1)", "assertEqual(1, 2)"))
        self.assertEqual((0, [], ""), self.run_script("HEAD", "--names"))
        self.assertEqual(1, self.run_script("HEAD")[0])

    def test_names_reports_a_missing_name(self):
        self.commit(test_a=A)
        self.write("test_a.py", A.replace("test_one", "test_uno"))
        code, lines, _ = self.run_script("--names", "HEAD")
        self.assertEqual(1, code)
        self.assertEqual(["missing test_one (test_a.py, AlphaTest)", "new test_uno (test_a.py, AlphaTest)"], lines)

    def test_a_new_test_alone_exits_0(self):
        self.commit(test_a=A)
        self.write("test_b.py", B)
        self.assertEqual((0, ["new test_three (test_b.py, BetaTest)"], ""), self.run_script("HEAD"))

    TWO = """
        import unittest

        class OneTest(unittest.TestCase):
            def test_same(self):
                self.assertEqual(1, 1)

        class TwoTest(unittest.TestCase):
            def test_same(self):
                self.assertEqual(2, 2)
    """

    def test_one_name_with_two_bodies_can_move_both(self):
        self.commit(test_a=self.TWO)
        (self.tmp / "tests" / "test_a.py").rename(self.tmp / "tests" / "test_c.py")
        self.write("test_c.py", self.TWO.replace("OneTest", "FirstTest").replace("TwoTest", "SecondTest"))
        self.assertEqual((0, [], ""), self.run_script("HEAD"))

    def test_one_name_with_two_bodies_changing_one_prints_one_changed_line(self):
        self.commit(test_a=self.TWO)
        self.write("test_a.py", self.TWO.replace("assertEqual(2, 2)", "assertEqual(2, 3)"))
        code, lines, _ = self.run_script("HEAD")
        self.assertEqual(1, code)
        self.assertEqual(["changed test_same (test_a.py, TwoTest)"], lines)

    def test_a_pair_twice_at_the_ref_must_be_twice_in_the_tree(self):
        twice = self.TWO.replace("assertEqual(2, 2)", "assertEqual(1, 1)")
        self.commit(test_a=twice)
        self.write("test_a.py", twice[:twice.index("class TwoTest")])
        code, lines, _ = self.run_script("HEAD")
        self.assertEqual(1, code)
        self.assertEqual(["missing test_same (test_a.py, TwoTest)"], lines)

    def test_an_unknown_ref_exits_2_without_a_traceback(self):
        self.commit(test_a=A)
        code, lines, err = self.run_script("no-such-ref")
        self.assertEqual((2, []), (code, lines))
        self.assertEqual(1, len(err.splitlines()))
        self.assertNotIn("Traceback", err)

    def test_no_ref_exits_2_without_a_traceback(self):
        self.commit(test_a=A)
        code, _, err = self.run_script()
        self.assertEqual(2, code)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
