"""factory/lib/ keeps ADR 10's shape: imports point one way and no module is over 400 lines."""

import ast
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env

# ADR 10's order: a module imports only from modules earlier in this list.
ORDER = [
    "config", "checkskey", "leakcheck", "reports", "conflicts", "tools", "paths", "store",
    "issue", "cost", "brain", "reviews", "owners", "stages", "syncbase", "commands",
]
MAX_LINES = 400
OVER_MAX_LINES = {"stages"}  # moved whole; step 7 splits it and drops this


def lib_imports(tree):
    """The lib module names a parsed module imports, in every import form."""
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name.split(".")[1] for a in node.names if a.name.startswith("lib.")]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module == "lib":
                names += [a.name for a in node.names]
            elif node.level == 0 and node.module and node.module.startswith("lib."):
                names.append(node.module.split(".")[1])
            elif node.level > 0:
                names += [node.module.split(".")[0]] if node.module else [a.name for a in node.names]
    return names


def layer_problems(lib):
    """Every module under a lib folder that is out of the order, imports backwards or is too long."""
    problems = []
    for path in sorted(lib.rglob("*.py")):
        if "__pycache__" in path.parts or path.name == "__init__.py":
            continue
        name = path.relative_to(lib).with_suffix("").as_posix()
        text = path.read_text()
        lines = len(text.removesuffix("\n").split("\n")) if text else 0  # split on newlines only, not form feeds
        if lines > MAX_LINES and name not in OVER_MAX_LINES:
            problems.append(f"{name}: {lines} lines, over {MAX_LINES}")
        if name not in ORDER:
            problems.append(f"{name}: not in the module order")
            continue
        for imported in lib_imports(ast.parse(text, str(path))):
            if imported not in ORDER:
                problems.append(f"{name}: imports {imported}, which is not in the module order")
            elif ORDER.index(imported) >= ORDER.index(name):
                problems.append(f"{name}: imports {imported}, which is not earlier in the order")
    return problems


class LayerTest(unittest.TestCase):
    def test_real_lib_keeps_the_order(self):
        self.assertEqual(layer_problems(SOURCE / "factory" / "lib"), [])


class LayerCheckTest(unittest.TestCase):
    """The check on a throwaway lib folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib = Path(tmp.name) / "lib"
        self.lib.mkdir()
        (self.lib / "__init__.py").write_text("")

    def module(self, name, text):
        (self.lib / f"{name}.py").write_text(text)

    def test_import_of_a_later_module_is_reported(self):
        self.module("config", "import json\n")
        self.module("leakcheck", "import os\n")
        for form in ("from lib import leakcheck\n", "from lib.leakcheck import load\n", "import lib.leakcheck\n",
                     "from . import leakcheck\n", "from .leakcheck import load\n", "from lib import checkskey\n"):
            with self.subTest(form=form):
                self.module("checkskey", form)
                self.assertEqual(len(layer_problems(self.lib)), 1, layer_problems(self.lib))

    def test_import_of_a_name_not_in_the_order_is_reported(self):
        self.module("store", "from lib import nope\n")
        self.assertEqual(layer_problems(self.lib), ["store: imports nope, which is not in the module order"])

    def test_module_not_in_the_order_is_reported(self):
        self.module("nope", "import json\n")
        self.assertEqual(layer_problems(self.lib), ["nope: not in the module order"])

    def test_module_of_401_lines_is_reported(self):
        self.module("config", "x = 1\n" * 401)
        self.assertEqual(layer_problems(self.lib), ["config: 401 lines, over 400"])

    def test_stages_over_400_lines_still_keeps_the_order(self):
        self.module("stages", "from lib import syncbase\n" + "x = 1\n" * 401)
        self.assertEqual(layer_problems(self.lib), ["stages: imports syncbase, which is not earlier in the order"])

    def test_module_of_400_lines_with_a_legal_import_passes(self):
        self.module("config", "import json\n")
        self.module("store", "from lib import config\n" + "x = 1\n" * 398 + "# page\x0c break\n")
        self.assertEqual(layer_problems(self.lib), [])


class ConfigImportTest(Env):
    def test_lib_config_imports_with_an_empty_config(self):
        (self.repo / "factory" / "config.json").write_text("{}\n")
        res = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import lib.config",
                              str(self.repo / "factory")], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
