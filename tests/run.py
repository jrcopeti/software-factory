"""Run the unit tests in parallel: one worker process per shard, the same tests as `unittest discover`.

  python3 tests/run.py    every test under tests/, split across FACTORY_TEST_JOBS workers (default: the CPU count)

Every worker runs the same discovery, sorts the tests by id and takes every Nth one, so it runs the
tests discovery found and never loads one again by name. A worker runs only while it holds one of
the machine's test slots, one per CPU, so several runs at once share the CPUs and don't crowd them.
Exit 0 only when discovery finds a test, every shard passes, and the shards together ran exactly
the tests discovery found.
"""

import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def discover():
    """Every test under tests/, sorted by id, so every process that finds the same tests has them in the same order."""
    def flatten(suite):
        for item in suite:
            if isinstance(item, unittest.TestSuite):
                yield from flatten(item)
            else:
                yield item
    found = flatten(unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)))
    return sorted(found, key=lambda test: test.id())


def take_slot():
    """Hold one of the machine's test slots until this process exits. Returns the open file that holds it."""
    folder = Path(os.environ.get("FACTORY_TEST_SLOT_DIR") or Path(tempfile.gettempdir()) / f"factory-test-slots-{os.getuid()}")
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        for i in range(os.cpu_count() or 1):
            slot = open(folder / f"slot-{i}", "w")
            try:
                fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return slot
            except OSError:
                slot.close()
        time.sleep(0.2)


def worker(index, jobs, report):
    """Run shard `index` of `jobs` and write what happened to `report`, which test output can't reach."""
    slot = take_slot()
    ran = []

    class Recording(unittest.TextTestResult):
        def startTest(self, test):
            super().startTest(test)
            ran.append(test.id())

    suite = unittest.TestSuite(discover()[index::jobs])
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=1, resultclass=Recording).run(suite)
    Path(report).write_text(json.dumps({"ran": ran, "ok": result.wasSuccessful()}))
    slot.close()
    return 0 if result.wasSuccessful() else 1


def main():
    started = time.time()
    found = Counter(test.id() for test in discover())
    if not found:
        print("FAILED: no tests found under tests/")
        return 1
    jobs = max(1, min(int(os.environ.get("FACTORY_TEST_JOBS") or os.cpu_count() or 1), sum(found.values())))
    reports = Path(tempfile.mkdtemp(prefix="factory-test-run-"))
    try:
        # round-robin shards, so one slow class spreads over every worker
        procs = [subprocess.Popen([sys.executable, __file__, "--worker", str(i), str(jobs), str(reports / str(i))],
                                  cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace") for i in range(jobs)]
        # drain every worker at once; communicate() one by one would leave the others' pipes to fill
        with ThreadPoolExecutor(jobs) as pool:
            outs = list(pool.map(lambda p: p.communicate()[0], procs))
        ran, failed = Counter(), 0
        for i, (p, out) in enumerate(zip(procs, outs)):
            try:
                report = json.loads((reports / str(i)).read_text())
            except (OSError, ValueError):
                report = {}  # the worker died before it finished
            ran.update(report.get("ran", []))
            if p.returncode != 0 or not report.get("ok"):
                failed += 1
                sys.stdout.write(out)
    finally:
        shutil.rmtree(reports, ignore_errors=True)
    print(f"Ran {sum(ran.values())} of {sum(found.values())} tests in {time.time() - started:.1f}s on {jobs} workers")
    if failed or ran != found:
        print(f"FAILED: {failed} of {jobs} shards failed" if failed else
              "FAILED: the shards did not run exactly the tests discovery found: "
              + ", ".join(sorted((found - ran) + (ran - found))[:10]))
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.path[0] = str(ROOT)  # the repo root, as `unittest discover -t .` has it, in place of tests/
    if sys.argv[1:2] == ["--worker"]:
        sys.exit(worker(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]))
    sys.exit(main())
