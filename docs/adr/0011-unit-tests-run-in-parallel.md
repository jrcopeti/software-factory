# 11. The unit tests run in parallel, through our own runner

Status: accepted, 2026-12-17

By step 35 of the [extraction plan](../extraction/PLAN.md), `factory/checks.sh` took about nine
minutes on the local machine. The gate runs it for every job. Nearly all of that time was the unit
tests, 765 of them one after another at about 0.7 seconds each. No single test was slow enough to be
worth fixing: the time went to the subprocesses each test starts, and to the harness building the same
repo and the same fake `gh` again for every test.

So `factory/checks.sh` runs the tests through `tests/run.py`, which splits them over one worker process
per CPU. It uses only the standard library, and four rules hold:

- **It runs what `unittest discover` finds, and proves it.** The run passes only if every worker passes
  and the tests the workers ran are exactly the tests discovery found. Finding no tests is a failure.
  Without this check a test that no worker picked up would look like a pass.
- **Workers report in a file.** Nothing a test prints can change the result.
- **Runs at once share the CPUs.** Several jobs can be in the gate together, so a worker runs only while
  it holds one of the machine's test slots, one per CPU.
- **Tests share only what they don't change.** The fake `gh` and the base repo are built once per
  process, and each test gets a link to the first and its own copy of the second. A test must not claim
  a fixed port or depend on the order it runs in.

On the local machine `factory/checks.sh` went from 8:57 to under two minutes, and five runs at once all
pass.

We tried three other ways and dropped them. Loading each worker's tests again by name broke modules that
skip themselves at import, and passed a failing class that shared its name with a passing one. Reading
the result from the printed summary let a test's own output change the count. With no limit across runs,
five at once put 40 workers on 8 cores and all five failed; fewer workers per run would have fixed that
but slowed down a run on its own.

`tests/run.py` decides whether the unit tests pass, and the gate runs the copy in the job's own branch.
A job could therefore weaken the runner that judges it, so `tests/run.py` is on `escalate_paths`: a job
may change it, but that PR waits for the owner. That covers edits to the runner
only. Every other file under `tests/` comes from the job's branch too, and its code runs inside the
runner: a module there that shadows a standard library one, or that exits the process while the tests
are being discovered, can end the run with a pass. Those files stay off the list because most jobs add
or change tests, so review is what catches a weakened test or a hijacked run.

The cost is a runner to maintain, with its own tests in `tests/test_repo_runner.py`, and tests that have to be
safe to run side by side. A test that depends on timing can now fail on a correct branch when the
machine is busy. `factory/checks.sh` falls back to `unittest discover` for a branch cut before the
runner existed.
