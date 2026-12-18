"""The layout of tests/: no test file imports another test file."""

import ast
import shutil
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]


def import_problems(folder):
    """One line per import of a tests.test_* module in the test_*.py files directly in folder."""
    problems = []
    for path in sorted(Path(folder).glob("test_*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            modules = []
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "tests":
                modules = [f"tests.{a.name}" for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules = [node.module]
            for module in modules:
                if module.startswith("tests.test_"):
                    problems.append(f"{path.name}:{node.lineno}: imports {module}")
    return problems


class RepoLayoutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="factory-test-layout-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_each_import_form_of_a_test_file_is_reported(self):
        (self.tmp / "test_a.py").write_text("import tests.test_x\n")
        (self.tmp / "test_b.py").write_text("import unittest\nfrom tests.test_y import Z\n")
        (self.tmp / "test_c.py").write_text("from tests import harness, test_w\n")
        self.assertEqual(import_problems(self.tmp), [
            "test_a.py:1: imports tests.test_x",
            "test_b.py:2: imports tests.test_y",
            "test_c.py:1: imports tests.test_w",
        ])

    def test_harness_and_helper_imports_are_not_reported(self):
        (self.tmp / "test_a.py").write_text(
            "import tests.harness\nfrom tests.harness import Env\nfrom tests import stage_env\n"
            "from tests.stage_env import NextEnv\n")
        self.assertEqual(import_problems(self.tmp), [])

    def test_the_real_tests_folder_has_no_test_file_importing_another(self):
        self.assertEqual(import_problems(SOURCE / "tests"), [])


if __name__ == "__main__":
    unittest.main()
