"""tests/run.py gives the outcome `unittest discover` gives, and the harness's copied repo names only its own folder."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env

PASSING = "import unittest\nclass A(unittest.TestCase):\n    def test_ok(self): pass\n"


class RunnerTest(unittest.TestCase):
    def run_py(self, jobs="2", **modules):
        """Run a copy of tests/run.py on a tiny project whose tests/ holds `modules`."""
        tmp = Path(tempfile.mkdtemp(prefix="factory-test-runner-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        (tmp / "tests").mkdir()
        (tmp / "tests" / "__init__.py").write_text("")
        shutil.copy2(SOURCE / "tests" / "run.py", tmp / "tests" / "run.py")
        for name, text in modules.items():
            (tmp / "tests" / f"{name}.py").write_text(text)
        res = subprocess.run([sys.executable, "tests/run.py"], cwd=tmp, env={**os.environ, "FACTORY_TEST_JOBS": jobs},
                             stdin=subprocess.DEVNULL, capture_output=True)
        return res.returncode, (res.stdout + res.stderr).decode(errors="replace")

    def test_passing_tests_exit_0_and_say_how_many_ran(self):
        code, out = self.run_py(test_a=PASSING, test_b=PASSING.replace("test_ok", "test_too"))
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 2 of 2 tests", out)

    def test_a_failing_test_exits_1_with_its_traceback(self):
        code, out = self.run_py(test_a=PASSING, test_b=PASSING.replace("pass", "self.fail('boom')"))
        self.assertEqual(code, 1, out)
        self.assertIn("AssertionError: boom", out)

    def test_a_module_that_fails_to_import_exits_1_with_its_traceback(self):
        code, out = self.run_py(test_a=PASSING, test_b="import no_such_module\n")
        self.assertEqual(code, 1, out)
        self.assertIn("No module named 'no_such_module'", out)

    def test_a_module_that_skips_itself_at_import_passes(self):
        code, out = self.run_py(test_a=PASSING, test_b="import unittest\nraise unittest.SkipTest('no tool')\n")
        self.assertEqual(code, 0, out)

    def test_no_tests_exits_1(self):
        code, out = self.run_py()
        self.assertEqual(code, 1, out)
        self.assertIn("no tests found", out)

    def test_a_failing_class_that_shares_its_name_with_a_passing_one_still_fails(self):
        code, out = self.run_py(test_a=(
            "import unittest\n"
            "for n in (1, 2):\n"
            "    class T(unittest.TestCase):\n"
            "        n = n\n"
            "        def test_it(self): self.assertEqual(self.n, 2)\n"
            "    globals()[f'T{n}'] = T\n"
            "del T\n"
            "T = T2\n"))
        self.assertEqual(code, 1, out)
        self.assertIn("AssertionError: 1 != 2", out)

    def test_classes_made_in_a_function_and_load_tests_doctests_pass(self):
        code, out = self.run_py(
            test_a="import unittest\ndef make(n):\n    class Case(unittest.TestCase):\n"
                   "        def test_it(self): self.assertTrue(n)\n    return Case\nOne = make(1)\nTwo = make(2)\n",
            test_b='import doctest\ndef double(n):\n    """\n    >>> double(2)\n    4\n    """\n    return n * 2\n'
                   "def load_tests(loader, tests, pattern):\n    tests.addTests(doctest.DocTestSuite(__name__))\n    return tests\n")
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 3 of 3 tests", out)

    def test_what_a_passing_test_prints_does_not_change_the_outcome(self):
        code, out = self.run_py(test_a=(
            "import os, unittest\nclass A(unittest.TestCase):\n"
            "    def test_1(self): print('Ran 1 test in 0.001s')\n"
            "    def test_2(self): os.write(1, b'\\xff\\xfe bytes\\n')\n"
            "    def test_3(self): pass\n    def test_4(self): pass\n"))
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 4 of 4 tests", out)

    def test_a_worker_that_dies_exits_1(self):
        code, out = self.run_py(test_a=(
            "import os, unittest\nclass A(unittest.TestCase):\n"
            "    def test_1(self): pass\n    def test_2(self): os.kill(os.getpid(), 9)\n"))
        self.assertEqual(code, 1, out)

    def test_a_bare_import_of_a_file_in_tests_fails_as_in_discover(self):
        code, out = self.run_py(test_a="import helper\n" + PASSING, helper="X = 1\n")
        self.assertEqual(code, 1, out)
        self.assertIn("No module named 'helper'", out)


class CopiedRepoTest(Env):
    def test_a_copied_repo_is_clean_and_names_only_its_own_folder(self):
        other = CopiedRepoTest("test_a_copied_repo_is_clean_and_names_only_its_own_folder")
        other.setUp()  # the second repo of this process, so a copy of the template for certain
        self.addCleanup(other.doCleanups)
        for name in ("config", "FETCH_HEAD"):
            text = (other.repo / ".git" / name).read_text()
            self.assertIn(str(other.tmp), text)
            self.assertEqual(text.count("factory-test-"), text.count(str(other.tmp)), text)
        self.assertEqual(other.git("status", "--porcelain", cwd=other.repo), "")
        other.git("fetch", "-q", "origin", cwd=other.repo)
        self.assertEqual(other.git("rev-parse", "origin/main", cwd=other.repo), other.git("rev-parse", "HEAD", cwd=other.repo))
