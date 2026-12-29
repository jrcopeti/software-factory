"""Run every test_*.py file under a folder, each in its own process and several at once.

  python3 smoke/run_tests.py [folder]    the folder is relative to the current directory (default: smoke)

Exit 0 only when a test file was found, every file passed and every folder could be opened."""

import argparse
import os
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


def find(folder):
    """The sorted paths of the test files under `folder`, relative to the current directory,
    and the error for each folder that can't be opened."""
    paths, errors = [], []
    for parent, _, names in os.walk(folder, onerror=errors.append):
        paths += [os.path.relpath(os.path.join(parent, name))
                  for name in names if name.startswith("test_") and name.endswith(".py")]
    return sorted(paths), errors


def passes(path):
    """True when the test file at `path` passes in a process of its own."""
    return subprocess.run([sys.executable, "-m", "unittest", path], stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def main():
    parser = argparse.ArgumentParser(description="Run every test_*.py file under a folder, several at once.")
    parser.add_argument("folder", nargs="?", default="smoke", help="default: %(default)s")
    folder = parser.parse_args().folder
    paths, errors = find(folder)
    with ThreadPoolExecutor(max(2, os.cpu_count() or 1)) as pool:
        results = list(pool.map(passes, paths))
    for path, passed in zip(paths, results):
        print("PASS" if passed else "FAIL", path)
        if not passed:
            print(f"  python3 -m unittest {shlex.quote(path)}")
    for error in errors:
        print(f"can't open {os.path.normpath(error.filename)}: {error.strerror}")
    if paths:
        print(f"{sum(results)} of {len(paths)} test files passed")
    else:
        print(f"no test files found in {os.path.normpath(folder)}")
    return 0 if paths and all(results) and not errors else 1


if __name__ == "__main__":
    sys.exit(main())
