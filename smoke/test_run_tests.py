"""Tests of smoke/run_tests.py, run as a person runs it, on small folders written for each test."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name("run_tests.py")


def case_file(body, imports=""):
    """The text of a test file whose one test runs `body`, a list of lines."""
    lines = "".join(f"        {line}\n" for line in body)
    return f"import unittest\n{imports}\n\nclass OneTest(unittest.TestCase):\n    def test_one(self):\n{lines}"


PASSING = case_file(["pass"])
FAILING = case_file(["self.fail('the failure of this file')"])


class RunTestsCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, files):
        for path, text in files.items():
            target = self.dir / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)

    def run_script(self, *args, cpus=None):
        """Run the script in the temporary directory. `cpus` sets the CPU count it sees, from Python 3.13 on."""
        env = {**os.environ, "PYTHON_CPU_COUNT": str(cpus)} if cpus else None
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.dir, env=env, input="typed\n",
                              capture_output=True, text=True)

    def assert_run(self, result, status, *lines):
        """The run printed exactly `lines`, wrote nothing to stderr and exited with `status`."""
        self.assertEqual(result.stdout.splitlines(), list(lines))
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, status)


class FindTest(RunTestsCase):
    def test_nested_files_run_and_other_names_do_not(self):
        self.write({"checks/test_a.py": PASSING, "checks/nested/deep/test_b.py": PASSING,
                    "checks/helper.py": FAILING, "checks/my_test_c.py": FAILING, "checks/test_notes.txt": "text",
                    "checks/test_d.copy": FAILING})
        self.assert_run(self.run_script("checks"), 0,
                        "PASS checks/nested/deep/test_b.py", "PASS checks/test_a.py", "2 of 2 test files passed")

    def test_the_default_folder_is_smoke_in_the_current_directory(self):
        self.write({"smoke/test_a.py": PASSING, "other/test_b.py": FAILING})
        self.assert_run(self.run_script(), 0, "PASS smoke/test_a.py", "1 of 1 test files passed")

    def test_other_spellings_of_the_folder_give_the_same_output(self):
        self.write({"smoke/test_a.py": PASSING})
        for folder in ("smoke/", "./smoke", "./smoke/"):
            with self.subTest(folder=folder):
                self.assert_run(self.run_script(folder), 0, "PASS smoke/test_a.py", "1 of 1 test files passed")

    def test_a_folder_with_no_test_files_exits_1(self):
        self.write({"smoke/helper.py": PASSING})
        self.assert_run(self.run_script("./smoke/"), 1, "no test files found in smoke")

    def test_a_missing_folder_is_named_and_exits_1(self):
        self.assert_run(self.run_script("./missing/"), 1,
                        "can't open missing: No such file or directory", "no test files found in missing")

    @unittest.skipIf(os.getuid() == 0, "root can read every folder")
    def test_an_unreadable_subfolder_is_named_and_the_other_files_run(self):
        self.write({"smoke/test_a.py": PASSING, "smoke/private/test_b.py": PASSING, "smoke/zone/test_c.py": PASSING})
        private = self.dir / "smoke/private"
        self.addCleanup(private.chmod, 0o755)
        private.chmod(0)
        self.assert_run(self.run_script("./smoke"), 1, "PASS smoke/test_a.py", "PASS smoke/zone/test_c.py",
                        "can't open smoke/private: Permission denied", "2 of 2 test files passed")


class ResultTest(RunTestsCase):
    def test_a_failing_file_exits_1_and_the_others_run(self):
        self.write({"smoke/test_a.py": PASSING, "smoke/test_b.py": FAILING, "smoke/test_c.py": PASSING})
        self.assert_run(self.run_script(), 1, "PASS smoke/test_a.py", "FAIL smoke/test_b.py",
                        "  python3 -m unittest smoke/test_b.py", "PASS smoke/test_c.py", "2 of 3 test files passed")

    def test_a_file_that_exits_with_status_2_fails(self):
        self.write({"smoke/test_a.py": case_file(["os._exit(2)"], "import os"), "smoke/test_b.py": PASSING})
        self.assert_run(self.run_script(), 1, "FAIL smoke/test_a.py", "  python3 -m unittest smoke/test_a.py",
                        "PASS smoke/test_b.py", "1 of 2 test files passed")

    def test_the_printed_command_shows_the_failure(self):
        for path in ("smoke/test_plain.py", "smoke/with space/test_spaced.py"):
            with self.subTest(path=path):
                self.write({path: FAILING})
                lines = self.run_script().stdout.splitlines()
                command = lines[lines.index(f"FAIL {path}") + 1]
                alone = subprocess.run(command, shell=True, cwd=self.dir, capture_output=True, text=True)
                self.assertNotEqual(alone.returncode, 0)
                self.assertIn("AssertionError: the failure of this file", alone.stderr)
                self.assertIn("Ran 1 test", alone.stderr)


class ProcessTest(RunTestsCase):
    def test_each_file_runs_in_its_own_process(self):
        first_in_process = case_file(["self.assertEqual(SEEN, [])", "SEEN.append(1)"], "from smoke.state import SEEN")
        self.write({"smoke/state.py": "SEEN = []\n", "smoke/test_a.py": first_in_process,
                    "smoke/test_b.py": first_in_process})
        self.assert_run(self.run_script(), 0,
                        "PASS smoke/test_a.py", "PASS smoke/test_b.py", "2 of 2 test files passed")

    def test_a_file_reads_no_input_and_its_output_is_hidden(self):
        self.write({"smoke/test_a.py": case_file(
            ["print('to stdout')", "print('to stderr', file=sys.stderr)", "self.assertEqual(sys.stdin.read(), '')"],
            "import sys")})
        self.assert_run(self.run_script(), 0, "PASS smoke/test_a.py", "1 of 1 test files passed")


class SameTimeTest(RunTestsCase):
    def write_waiting(self, count):
        """Test files that each write a marker, then pass only once all `count` markers exist."""
        self.write({f"smoke/test_{i}.py": case_file(
            [f"Path('marker-{i}').touch()", "deadline = time.monotonic() + 60",
             f"while len(list(Path().glob('marker-*'))) < {count}:",
             "    self.assertLess(time.monotonic(), deadline, 'the other files never started')",
             "    time.sleep(0.05)"], "import time\nfrom pathlib import Path") for i in range(count)})

    def test_two_files_overlap_even_on_one_cpu(self):
        self.write_waiting(2)
        self.assert_run(self.run_script(cpus=1), 0,
                        "PASS smoke/test_0.py", "PASS smoke/test_1.py", "2 of 2 test files passed")

    @unittest.skipIf(sys.version_info < (3, 13), "PYTHON_CPU_COUNT needs Python 3.13")
    def test_as_many_files_overlap_as_there_are_cpus(self):
        self.write_waiting(4)
        self.assertEqual(self.run_script(cpus=4).returncode, 0)

    @unittest.skipIf(sys.version_info < (3, 13), "PYTHON_CPU_COUNT needs Python 3.13")
    def test_no_more_than_two_files_overlap_on_one_cpu(self):
        self.write({f"smoke/test_{i}.py": case_file(
            [f"marker = Path('running-{i}')", "marker.touch()", "time.sleep(1)",
             "running = len(list(Path().glob('running-*')))", "marker.unlink()", "self.assertLessEqual(running, 2)"],
            "import time\nfrom pathlib import Path") for i in range(3)})
        self.assertEqual(self.run_script(cpus=1).returncode, 0)


if __name__ == "__main__":
    unittest.main()
