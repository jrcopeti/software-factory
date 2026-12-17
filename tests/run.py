"""Run the unit tests in parallel: one worker process per shard, the same tests as `unittest discover`.

  python3 tests/run.py            every test under tests/, split across FACTORY_TEST_JOBS workers (default: the CPU count)
  python3 tests/run.py --worker   internal: run the test ids read from stdin

Exit 0 only when every shard passes and the shards ran exactly the tests discovery found.
"""

import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def worker():
    suite = unittest.defaultTestLoader.loadTestsFromNames(sys.stdin.read().split())
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def main():
    started = time.time()
    tests = list(flatten(unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))))
    broken = [t for t in tests if type(t).__module__ == "unittest.loader"]  # a module that failed to import
    if broken:
        unittest.TextTestRunner(verbosity=1).run(unittest.TestSuite(broken))
        return 1
    ids = sorted(t.id() for t in tests)
    jobs = max(1, min(int(os.environ.get("FACTORY_TEST_JOBS") or os.cpu_count() or 1), len(ids)))
    shards = [ids[i::jobs] for i in range(jobs)]  # round-robin, so one slow class spreads over every worker
    procs = [subprocess.Popen([sys.executable, __file__, "--worker"], cwd=ROOT, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in shards]
    # feed and drain every worker at once; communicate() one by one would leave the others' pipes to fill
    with ThreadPoolExecutor(len(procs)) as pool:
        outs = list(pool.map(lambda pair: pair[0].communicate("\n".join(pair[1]))[0], zip(procs, shards)))
    ran, failed = 0, 0
    for p, out in zip(procs, outs):
        m = re.search(r"^Ran (\d+) tests? in", out, re.M)
        ran += int(m.group(1)) if m else 0
        if p.returncode != 0 or not m:
            failed += 1
            sys.stdout.write(out)
    print(f"Ran {ran} of {len(ids)} tests in {time.time() - started:.1f}s on {jobs} workers")
    if failed or ran != len(ids):
        print(f"FAILED: {failed} of {jobs} shards failed" if failed else "FAILED: the shards did not run every discovered test")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    sys.exit(worker() if sys.argv[1:] == ["--worker"] else main())
