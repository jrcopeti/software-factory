"""Check that the test methods in tests/ are the same as at a git ref.

  python3 tests/same_tests.py <ref>            print each test that changed, went missing or is new
  python3 tests/same_tests.py <ref> --names    compare test names only

A test is a pair of its name and a hash of its parsed function (decorators, arguments and body, so
comments, blank lines and line numbers don't count). The file and the class are not part of the pair.
Both sides are multisets of pairs: a pair at the ref twice must be in the tree twice.
Prints `<changed|missing|new> <name> (<file>, <class>)`, sorted, and nothing when the tests are the same.
Exit 1 when a line says `changed` or `missing`, 0 otherwise, 2 for a bad ref or bad arguments.
"""

import ast
import fnmatch
import hashlib
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Failure(Exception):
    pass


def git(*args):
    res = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, encoding="utf-8")
    if res.returncode:
        raise Failure(f"git {args[0]} failed: {res.stderr.strip() or 'no output'}".splitlines()[0])
    return res.stdout


def collect(source, filename):
    """Every `test_*` method directly in a class body of `source`, as (name, hash, file, class)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise Failure(f"{filename}: {e.msg} (line {e.lineno})")
    found = []
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        for node in cls.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                digest = hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
                found.append((node.name, digest, filename, cls.name))
    return found


def at_ref(ref):
    """The tests in tests/test_*.py at `ref`, read through git."""
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                      cwd=ROOT, capture_output=True).returncode:
        raise Failure(f"unknown ref: {ref}")
    found = []
    for path in git("ls-tree", "--name-only", ref, "tests/").splitlines():
        if fnmatch.fnmatch(path, "tests/test_*.py") and path.count("/") == 1:
            found += collect(git("show", f"{ref}:{path}"), path.split("/")[1])
    return found


def in_tree():
    """The tests in tests/test_*.py on disk."""
    found = []
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        found += collect(path.read_text(encoding="utf-8"), path.name)
    return found


def compare(old, new, names_only):
    """Result lines (word, name, file, class): what is left of each side after equal keys cancel one for one."""
    where = {"old": defaultdict(list), "new": defaultdict(list)}
    for side, tests in (("old", old), ("new", new)):
        for name, digest, file, cls in tests:
            where[side][name if names_only else (name, digest)].append((file, cls))
    left = {"old": defaultdict(list), "new": defaultdict(list)}
    for key in set(where["old"]) | set(where["new"]):
        a, b = sorted(where["old"].get(key, [])), sorted(where["new"].get(key, []))
        cancelled = min(len(a), len(b))
        name = key if names_only else key[0]
        left["old"][name] += a[cancelled:]
        left["new"][name] += b[cancelled:]
    lines = []
    for name in set(left["old"]) | set(left["new"]):
        a, b = sorted(left["old"][name]), sorted(left["new"][name])
        paired = 0 if names_only else min(len(a), len(b))
        lines += [("changed", name, *loc) for loc in b[:paired]]
        lines += [("missing", name, *loc) for loc in a[paired:]]
        lines += [("new", name, *loc) for loc in b[paired:]]
    return sorted(lines)


def main(argv):
    names_only = "--names" in argv
    refs = [a for a in argv if a != "--names"]
    if len(refs) != 1 or refs[0].startswith("-"):
        raise Failure("usage: python3 tests/same_tests.py <ref> [--names]")
    lines = compare(at_ref(refs[0]), in_tree(), names_only)
    for word, name, file, cls in lines:
        print(f"{word} {name} ({file}, {cls})")
    return 1 if any(line[0] != "new" for line in lines) else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Failure as e:
        print(f"same_tests.py: {e}", file=sys.stderr)
        sys.exit(2)
