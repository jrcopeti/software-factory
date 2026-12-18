"""The scans that keep `pr merge`, forced pushes and rebases out of factory/bin/ and factory/lib/."""

import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env


def lib_modules(factory):
    """Every .py file under factory/lib/, recursive, skipping __pycache__."""
    return sorted(p for p in (factory / "lib").rglob("*.py") if "__pycache__" not in p.parts)


def merge_problems(factory):
    """`pr merge` calls in factory/bin/* and factory/lib/ outside the one module-level cmd_merge."""
    pattern = re.compile(r"""pr["',\s]+merge\b""")
    files = [p for p in sorted((factory / "bin").iterdir()) if p.is_file()] + lib_modules(factory)
    owners = [p for p in files if any(l.startswith("def cmd_merge(") for l in p.read_text().splitlines())]
    problems = []
    if len(owners) > 1:
        problems.append(f"cmd_merge defined in more than one file: {[str(p.relative_to(factory)) for p in owners]}")
    for path in files:
        lines = path.read_text().splitlines()
        for n, line in enumerate(lines, 1):
            if not pattern.search(line):
                continue
            owner = next((l for l in reversed(lines[:n]) if l.startswith("def ")), "")
            if owners != [path] or not owner.startswith("def cmd_merge("):
                problems.append(f"{path.relative_to(factory)}:{n} calls pr merge in `{owner}`")
    return problems


def force_problems(factory):
    """`rebase` anywhere, or a forced push, in factory/bin/job and factory/lib/."""
    problems = []
    for path in [factory / "bin" / "job", *lib_modules(factory)]:
        text = path.read_text()
        if "rebase" in text:
            problems.append(f"{path.relative_to(factory)} mentions rebase")
        for n, line in enumerate(text.splitlines(), 1):
            if '"push"' in line and re.search(r'--force|"-f"|"\+', line):
                problems.append(f"{path.relative_to(factory)}:{n} forces a push: {line}")
    return problems


class NoMergeTest(Env):
    def test_pr_merge_only_inside_job_merge(self):
        self.assertEqual(merge_problems(SOURCE / "factory"), [])

    def test_job_never_forces_or_rebases(self):
        self.assertEqual(force_problems(SOURCE / "factory"), [])


class GuardScanTest(unittest.TestCase):
    """The two scans above, run on a temp copy of factory/bin/ and the whole factory/lib/ tree."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.factory = Path(tmp.name) / "factory"
        (self.factory / "bin").mkdir(parents=True)
        for src in (SOURCE / "factory" / "bin").iterdir():
            if src.is_file():
                shutil.copy2(src, self.factory / "bin" / src.name)
        shutil.copytree(
            SOURCE / "factory" / "lib",
            self.factory / "lib",
            ignore=shutil.ignore_patterns("__pycache__"),
        )

    def add_to_lib(self, text, name="config.py"):
        with open(self.factory / "lib" / name, "a") as f:
            f.write(text)

    def test_unmodified_copy_reports_nothing(self):
        self.assertEqual(merge_problems(self.factory), [])
        self.assertEqual(force_problems(self.factory), [])

    def test_pr_merge_in_lib_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    gh("pr", "merge", "1")\n')
        self.assertEqual(len(merge_problems(self.factory)), 1)

    def test_second_cmd_merge_in_lib_is_reported(self):
        self.add_to_lib('\ndef cmd_merge(args):\n    gh("pr", "merge", "1")\n')
        problems = merge_problems(self.factory)
        self.assertTrue(any("more than one file" in p for p in problems), problems)
        self.assertTrue(any(p.startswith("lib/config.py:") for p in problems), problems)

    def test_forced_push_in_lib_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    git("push", "--force", "origin")\n')
        self.assertEqual(len(force_problems(self.factory)), 1)

    def test_pr_merge_in_a_stages_module_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    gh("pr", "merge", "1")\n', "stages/build.py")
        problems = merge_problems(self.factory)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("lib/stages/build.py:"), problems)

    def test_forced_push_in_a_stages_module_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    git("push", "--force", "origin")\n', "stages/build.py")
        problems = force_problems(self.factory)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("lib/stages/build.py:"), problems)

    def test_rebase_in_lib_is_reported(self):
        self.add_to_lib('\ndef sneak():\n    git("rebase", "origin/main")\n')
        self.assertEqual(force_problems(self.factory), ["lib/config.py mentions rebase"])


if __name__ == "__main__":
    unittest.main()
