"""tests/run.py gives the outcome `unittest discover` gives, and the harness's copied repo names only its own folder."""

import fcntl
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

from tests.git_env import clean_env
from tests.harness import SOURCE, Env

PASSING = "import unittest\nclass A(unittest.TestCase):\n    def test_ok(self): pass\n"


class RunnerTest(unittest.TestCase):
    def setUp(self):
        # a tiny project with test slots of its own, so its workers never wait for the slots this suite holds
        self.tmp = Path(tempfile.mkdtemp(prefix="factory-test-runner-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "slots").mkdir()
        (self.tmp / "tests").mkdir()
        (self.tmp / "tests" / "__init__.py").write_text("")
        shutil.copy2(SOURCE / "tests" / "run.py", self.tmp / "tests" / "run.py")

    def run_py(self, jobs="2", **modules):
        """Run the copied tests/run.py with `modules` in the project's tests/."""
        for name, text in modules.items():
            (self.tmp / "tests" / f"{name}.py").write_text(dedent(text))
        env = clean_env(FACTORY_TEST_JOBS=jobs, FACTORY_TEST_SLOT_DIR=str(self.tmp / "slots"))
        res = subprocess.run([sys.executable, "tests/run.py"], cwd=self.tmp, env=env,
                             stdin=subprocess.DEVNULL, capture_output=True)
        return res.returncode, (res.stdout + res.stderr).decode(errors="replace")

    def test_passing_tests_exit_0_and_say_how_many_ran(self):
        code, out = self.run_py(test_a=PASSING, test_b=PASSING.replace("test_ok", "test_too"))
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 2 of 2 tests", out)
        self.assertIn("on 2 workers", out)

    def test_factory_test_jobs_sets_the_worker_count(self):
        code, out = self.run_py(jobs="1", test_a=PASSING, test_b=PASSING.replace("test_ok", "test_too"))
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 2 of 2 tests", out)
        self.assertIn("on 1 workers", out)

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
        code, out = self.run_py(test_a="""
            import unittest
            for n in (1, 2):
                class T(unittest.TestCase):
                    n = n
                    def test_it(self): self.assertEqual(self.n, 2)
                globals()[f'T{n}'] = T
            del T
            T = T2
            """)
        self.assertEqual(code, 1, out)
        self.assertIn("AssertionError: 1 != 2", out)

    def test_classes_made_in_a_function_and_load_tests_doctests_pass(self):
        code, out = self.run_py(
            test_a="""
                import unittest
                def make(n):
                    class Case(unittest.TestCase):
                        def test_it(self): self.assertTrue(n)
                    return Case
                One = make(1)
                Two = make(2)
                """,
            test_b='''
                import doctest
                def double(n):
                    """
                    >>> double(2)
                    4
                    """
                    return n * 2
                def load_tests(loader, tests, pattern):
                    tests.addTests(doctest.DocTestSuite(__name__))
                    return tests
                ''')
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 3 of 3 tests", out)

    def test_a_test_that_no_worker_ran_exits_1(self):
        # the workers find as many tests as the parent, but not the same ones, so test_b never runs
        code, out = self.run_py(test_a="""
            import sys, unittest
            class A(unittest.TestCase):
                def test_a(self): pass
                def test_b(self): pass
            def load_tests(loader, tests, pattern):
                names = ['test_a', 'test_a'] if '--worker' in sys.argv else ['test_a', 'test_b']
                return unittest.TestSuite(A(n) for n in names)
            """)
        self.assertEqual(code, 1, out)
        self.assertIn("did not run exactly the tests discovery found", out)
        self.assertIn("test_b", out)

    def test_tests_added_in_a_different_order_in_each_process_all_run(self):
        # each worker gets the two tests in another order; unsorted, both would take test_a and nobody the failing test_b
        code, out = self.run_py(test_a="""
            import sys, unittest
            class A(unittest.TestCase):
                def test_a(self): pass
                def test_b(self): self.fail('boom')
            def load_tests(loader, tests, pattern):
                names = ['test_b', 'test_a'] if sys.argv[1:3] == ['--worker', '1'] else ['test_a', 'test_b']
                return unittest.TestSuite(A(n) for n in names)
            """)
        self.assertEqual(code, 1, out)
        self.assertIn("AssertionError: boom", out)

    def test_what_a_passing_test_prints_does_not_change_the_outcome(self):
        code, out = self.run_py(test_a=r"""
            import os, unittest
            class A(unittest.TestCase):
                def test_1(self): print('Ran 1 test in 0.001s')
                def test_2(self): os.write(1, b'\xff\xfe bytes\n')
                def test_3(self): pass
                def test_4(self): pass
            """)
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 4 of 4 tests", out)

    def test_a_worker_that_dies_exits_1(self):
        code, out = self.run_py(test_a="""
            import os, unittest
            class A(unittest.TestCase):
                def test_1(self): pass
                def test_2(self): os.kill(os.getpid(), 9)
            """)
        self.assertEqual(code, 1, out)

    def test_a_bare_import_of_a_file_in_tests_fails_as_in_discover(self):
        code, out = self.run_py(test_a="import helper\n" + PASSING, helper="X = 1\n")
        self.assertEqual(code, 1, out)
        self.assertIn("No module named 'helper'", out)

    def test_workers_run_only_while_they_hold_a_slot(self):
        # every slot but one is taken, so the three workers run one after another
        for i in range((os.cpu_count() or 1) - 1):
            slot = open(self.tmp / "slots" / f"slot-{i}", "w")
            self.addCleanup(slot.close)
            fcntl.flock(slot, fcntl.LOCK_EX)
        log = self.tmp / "log"
        code, out = self.run_py(jobs="3", test_a=f"""
            import time, unittest
            class A(unittest.TestCase):
                def mark(self, word):
                    with open({str(log)!r}, 'a') as f: f.write(word + ' ')
                def one(self): self.mark('start'); time.sleep(0.3); self.mark('end')
                test_1 = test_2 = test_3 = one
            """)
        self.assertEqual(code, 0, out)
        self.assertIn("on 3 workers", out)
        self.assertEqual(log.read_text().split(), ["start", "end"] * 3)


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
