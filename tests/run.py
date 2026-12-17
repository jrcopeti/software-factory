"""Run the unit tests in parallel: one worker process per shard, the same tests as `unittest discover`.

  python3 tests/run.py    every test under tests/, split across FACTORY_TEST_JOBS workers (default: the CPU count)

Every worker runs the same discovery and takes every Nth test, so it runs the tests discovery found
and never loads one again by name. Exit 0 only when discovery finds a test, every shard passes, and
the shards together ran as many tests as discovery found.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def discover():
    """Every test under tests/, in discovery order, which is the same in every process."""
    def flatten(suite):
        for item in suite:
            if isinstance(item, unittest.TestSuite):
                yield from flatten(item)
            else:
                yield item
    return list(flatten(unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))))


def worker(index, jobs, report):
    """Run shard `index` of `jobs` and write what happened to `report`, which test output can't reach."""
    tests = discover()
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(unittest.TestSuite(tests[index::jobs]))
    Path(report).write_text(json.dumps({"found": len(tests), "ran": result.testsRun, "ok": result.wasSuccessful()}))
    return 0 if result.wasSuccessful() else 1


def main():
    started = time.time()
    found = len(discover())
    if not found:
        print("FAILED: no tests found under tests/")
        return 1
    jobs = max(1, min(int(os.environ.get("FACTORY_TEST_JOBS") or os.cpu_count() or 1), found))
    reports = Path(tempfile.mkdtemp(prefix="factory-test-run-"))
    try:
        # round-robin shards, so one slow class spreads over every worker
        procs = [subprocess.Popen([sys.executable, __file__, "--worker", str(i), str(jobs), str(reports / str(i))],
                                  cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace") for i in range(jobs)]
        # drain every worker at once; communicate() one by one would leave the others' pipes to fill
        with ThreadPoolExecutor(jobs) as pool:
            outs = list(pool.map(lambda p: p.communicate()[0], procs))
        ran, failed = 0, 0
        for i, (p, out) in enumerate(zip(procs, outs)):
            try:
                report = json.loads((reports / str(i)).read_text())
            except (OSError, ValueError):
                report = {}  # the worker died before it finished
            ran += report.get("ran", 0)
            if p.returncode != 0 or not report.get("ok") or report.get("found") != found:
                failed += 1
                sys.stdout.write(out)
    finally:
        shutil.rmtree(reports, ignore_errors=True)
    print(f"Ran {ran} of {found} tests in {time.time() - started:.1f}s on {jobs} workers")
    if failed or ran != found:
        print(f"FAILED: {failed} of {jobs} shards failed" if failed else "FAILED: the shards did not run every discovered test")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.path[0] = str(ROOT)  # the repo root, as `unittest discover -t .` has it, in place of tests/
    if sys.argv[1:2] == ["--worker"]:
        sys.exit(worker(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]))
    sys.exit(main())
