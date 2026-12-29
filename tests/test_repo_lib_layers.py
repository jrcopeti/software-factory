"""factory/lib/ keeps ADR 10's shape and every stage has a module."""

import ast
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env

sys.path.insert(0, str(SOURCE / "factory"))
from lib.stages.machine import STAGES
from lib.store import TRANSITIONS

STAGE_MODULES = ("intake", "spec", "build", "prose", "gate", "review", "approve", "waiting")
# ADR 10's order: a module imports only from modules in earlier entries. The stage modules share one entry,
# so none of them imports another.
ORDER = [
    "config", "checkskey", "leakcheck", "reports", "board", "dashboard_server", "conflicts", "tools", "paths", "store",
    "issue", "cost", "brain", "digest", "reviews", "owners",
    "stages/shared", {f"stages/{name}" for name in STAGE_MODULES}, "stages/machine",
    "syncbase", "commands",
]
RANK = {name: i for i, entry in enumerate(ORDER) for name in (entry if isinstance(entry, set) else [entry])}
MAX_LINES = 400


def lib_imports(tree, lib, package):
    """The lib modules a parsed module in package imports, in every import form, named by their path under lib."""
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += ["/".join(a.name.split(".")[1:]) for a in node.names if a.name.startswith("lib.")]
        elif isinstance(node, ast.ImportFrom):
            module = node.module.split(".") if node.module else []
            if node.level:
                parts = [*package[:len(package) - node.level + 1], *module]
            elif module[:1] == ["lib"]:
                parts = module[1:]
            else:
                continue
            folder = lib.joinpath(*parts)
            if not parts:
                names += [a.name for a in node.names]
            elif folder.is_dir():  # a name from a package is a module of it, or else the package itself
                names += ["/".join([*parts, a.name] if (folder / f"{a.name}.py").exists() else parts)
                          for a in node.names]
            else:
                names.append("/".join(parts))
    return names


def layer_problems(lib):
    """Every module under a lib folder that is out of the order, imports backwards or is too long."""
    problems = []
    for path in sorted(lib.rglob("*.py")):
        if "__pycache__" in path.parts or path.name == "__init__.py":
            continue
        relative = path.relative_to(lib).with_suffix("")
        name = relative.as_posix()
        text = path.read_text()
        lines = len(text.removesuffix("\n").split("\n")) if text else 0  # split on newlines only, not form feeds
        if lines > MAX_LINES:
            problems.append(f"{name}: {lines} lines, over {MAX_LINES}")
        if name not in RANK:
            problems.append(f"{name}: not in the module order")
            continue
        for imported in lib_imports(ast.parse(text, str(path)), lib, list(relative.parent.parts)):
            if imported not in RANK:
                problems.append(f"{name}: imports {imported}, which is not in the module order")
            elif RANK[imported] >= RANK[name]:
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
        path = self.lib / f"{name}.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)

    def stages(self):
        for name in ("shared", "intake", "spec", "machine"):
            self.module(f"stages/{name}", "")

    def assert_each_form_is_reported(self, name, imported):
        for form in (f"from lib.stages.{imported} import x\n", f"from lib.stages import {imported}\n",
                     f"import lib.stages.{imported}\n", f"from .{imported} import x\n", f"from . import {imported}\n"):
            with self.subTest(form=form):
                self.module(f"stages/{name}", form)
                self.assertEqual(layer_problems(self.lib),
                                 [f"stages/{name}: imports stages/{imported}, which is not earlier in the order"])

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

    def test_stage_module_importing_another_stage_module_is_reported(self):
        self.stages()
        for name, imported in (("intake", "spec"), ("spec", "intake")):
            self.assert_each_form_is_reported(name, imported)
            self.module(f"stages/{name}", "")

    def test_shared_importing_a_stage_module_is_reported(self):
        self.stages()
        self.assert_each_form_is_reported("shared", "intake")

    def test_stage_module_importing_machine_is_reported(self):
        self.stages()
        self.assert_each_form_is_reported("intake", "machine")

    def test_machine_importing_a_stage_module_and_shared_passes(self):
        self.stages()
        self.module("stages/machine", "from lib.stages import intake, shared\nfrom . import spec\n")
        self.assertEqual(layer_problems(self.lib), [])

    def test_import_of_the_stages_package_itself_is_reported(self):
        self.stages()
        for form in ("from lib import stages\n", "from lib.stages import nope\n"):
            with self.subTest(form=form):
                self.module("syncbase", form)
                self.assertEqual(layer_problems(self.lib),
                                 ["syncbase: imports stages, which is not in the module order"])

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


class StagesTest(unittest.TestCase):
    def test_every_stage_has_a_module_with_route_and_move(self):
        for stage in TRANSITIONS:
            with self.subTest(stage=stage):
                module = STAGES.get(stage)
                self.assertTrue(callable(getattr(module, "route", None)), f"no route for {stage}")
                self.assertTrue(callable(getattr(module, "move", None)), f"no move for {stage}")


if __name__ == "__main__":
    unittest.main()
