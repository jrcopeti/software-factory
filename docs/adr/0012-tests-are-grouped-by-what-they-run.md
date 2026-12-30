# 12. Tests are grouped by what they run

Status: accepted, 2026-12-18

By the end of the [job refactor](../job-refactor/PLAN.md), `tests/` held 43 files in one folder, and
a file's name said when its tests were written more often than what they test. `test_next.py` had
112 tests for every stage at once. `test_job.py` held five unrelated things. `test_fewer_reviewers.py`
and `test_fix_pass.py` are named after plan steps. Six test files imported helpers from another test
file, so a split of one could break another. A builder adding a test had to grep to find where it
goes, and often added it to whichever file was open.

So a test's file is decided by what the test runs, and the file's prefix says which rule put it
there:

- **`test_stage_<stage>`: `job next` and `job advance` on a job in that stage.** The stage is the one
  the job is in when the command under test runs. `needs-info`, `needs-human`, `approved` and
  `merged` share `test_stage_waiting`.
- **`test_cmd_<command>`: any other `job` command,** and what `next` and `advance` do for every
  stage alike (legal moves, the event log, a walk across a whole round).
- **`test_gate`, `test_preflight`, `test_leak_push`, `test_install`, `test_dashboard`: the other scripts.**
- **`test_config_<key>`: one `factory/config.json` key that several scripts read,** such as
  `concurrency`, which `job create`, `job queue` and `preflight` all check.
- **`test_agent_<agent>` and `test_skill_<skill>`: the text of a prompt,** and the scripts a skill
  ships.
- **`test_repo_<what>`: the shape of the repo itself:** the import order in `factory/lib/`, the scans
  for a second merge path, the test runner, and this layout.

Three more rules keep it that way:

- **Helpers live outside test files.** A class or function that two test files use goes in a module
  that is not named `test_*`, beside `tests/harness.py`. No test file imports another, and
  `tests/test_repo_layout.py` fails when one does, or when a test file has none of the prefixes.
- **A file is split by a second word, in its own step.** There is no line limit. When a file gets
  hard to read it becomes two (`test_stage_review_reports`, `test_stage_review_reviewers`), through
  an add-step, never inside a PR that adds a feature.
- **A move changes no test.** `tests/same_tests.py <ref>` compares every test method's name and body
  with the ones at `<ref>` and fails when one is missing or changed.

We looked at two other layouts. One file per `factory/lib/` module would tie the tests to the code
they should be free of: nearly every test runs a real command in a temporary repo, one command
passes through `store`, `reviews`, `owners` and a stage module, and that is why the job refactor
moved about two thousand lines with almost no test edits. Subfolders would give the same grouping as
the prefixes, but six files find the repo root by counting parent folders, and a folder without an
`__init__.py` would drop its tests from discovery with nothing failing.

The cost is that some names are long, and a feature that crosses scripts is tested in more than one
file: the leak check has tests under `test_gate`, `test_preflight` and `test_stage_intake`. The
prefix rule decides those cases the same way every time, which matters more here than keeping a
feature in one place.
