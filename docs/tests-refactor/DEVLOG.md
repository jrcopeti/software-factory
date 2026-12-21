# Tests refactor: devlog

## 2026-12-18: Tests refactor planned (steps 0 to 6)

The job refactor left `tests/` as it was on purpose: the tests were the net that made the moves
safe. With that epic done, the owner asked what to do with them: leave them, split them along the
new modules, or group them by some other rule.

`tests/` held 43 files in one folder, about 10,300 lines and 846 test methods. Nearly all of them
run a real command (`job`, `gate`, `preflight`, the installer) in a temporary repo with a fake `gh`.
That is why the job refactor moved about two thousand lines with almost no test edits, so the plan
keeps it and does not group tests by `factory/lib/` module.

Reading the files found three real problems. Six test files import helpers from another test file,
one of them (`test_prose.py`) by borrowing six methods of `ResolveTest`. A few files hold unrelated
things: `test_next.py` has 112 tests for every stage, and `test_job.py` has transitions, the merge
scans, concurrency, branch names and six tests of `preflight`. And several files are named after
the plan step that wrote them.

The grill settled these:

- **Group by what a test runs.** A `job next` or `job advance` test goes by the stage the job is in.
  Other `job` commands go by command, and the other scripts by script. ADR 12 records it.
- **One flat folder with prefixes, no subfolders.** Subfolders risk dropping tests from discovery
  without a failure.
- **A move changes no test,** and `tests/same_tests.py` proves it against the base branch. The
  script stays as a tool for later splits.
- **No line limit.** The owner's point: tests only grow, so a limit would force a split inside an
  unrelated PR. A file is split by a second word, through an add-step.
- **Small files that test the same script or prompt merge,** one class per old file.
- **The factory builds each step, alone,** since every job adds tests.

Mapping every class to a file changed four things the grill had not fixed, each recorded in the
plan's Decisions or in ADR 12:

- The `test_prompt_` prefix became two, `test_agent_` and `test_skill_`, because a skill's tests
  cover its scripts as well as its text.
- A `test_config_` prefix was added for one config key that several scripts read (`concurrency`,
  `conflicts`, `brain`). Without it those classes would be cut into pieces of two or three tests.
- `NextEnv` goes to its own module, `tests/stage_env.py`, not into `tests/harness.py`. The
  route-table helpers have to move with it, since `RouteTableTest` is split over several files.
- The doc edit that would have stopped at `needs-human` went away: `tests/test_config_literals.py`
  keeps its name, so `AGENTS.md` is not touched. Step 6 still stops there, for the `## Tests`
  section it adds to `factory/project.md`.

The build stage turned out small enough to need no second file. Review gets three files, prose two
and gate two.

The code review of the plan found four faults, all fixed before the plan PR opened. The epic's Done
when could never pass, because step 1 changes six bodies on purpose. Step 3 merged two files that
each define `NAME` with its own value, so they stay apart. Step 2 split the users of three `NextTest`
helpers over several files, so step 1 now moves those helpers into `NextEnv`. And step 0 did not say
that `same_tests.py` compares pairs of name and body, which matters because three test names are
used in more than one class today.

## 2026-12-18: step 0 built (#310)

`tests/same_tests.py <ref> [--names]` compares the test methods at a git ref with the working tree.
It reads `tests/test_*.py` directly in `tests/` at the ref through `git ls-tree` and `git show`, never
checking anything out, and the same files on disk. In every class, at any depth, each function directly
in the class body whose name starts with `test_` becomes a pair of its name and a sha256 of
`ast.dump` of the whole function node, without line attributes. Decorators, arguments, body and
docstring count; comments, blank lines and line numbers don't. The file and the class are not part of
the pair.

Both sides are multisets of pairs. Equal pairs cancel one for one, so a pair at the ref twice must be in
the tree twice. For each name, the leftover ref pairs and leftover tree pairs are matched one to one in
sorted order and each match prints `changed`. Leftover ref pairs print `missing`, leftover tree pairs
print `new`. With `--names` the multisets hold names only, so it prints `missing` and `new` once per
missing or extra copy and never `changed`.

Each line is `<word> <name> (<file>, <class>)`, sorted: the tree location for `changed` and `new`, the
ref location for `missing`. Nothing differing prints nothing. Exit 1 when a `changed` or `missing` line
was printed, 0 otherwise (`new` alone exits 0), and 2 with one stderr line for an unknown ref or bad
arguments, so a typo is never read as a changed test.

`tests/test_repo_same_tests.py` runs a copy of the script in a temporary git repo and covers the plan's
Done when (a) to (e) plus the unknown ref. Against `origin/main` the branch prints only `new` lines.

## 2026-12-18: step 1 built (#311)

Step 1 moved the helpers that test files borrowed from each other into five modules in `tests/` that
are not named `test_*`, so discovery never runs them as tests and no test file imports another.

- `tests/stage_env.py` took the nine constants and `NextEnv` of `test_next.py`, plus `spec`, `changes`
  and `small_conflict` from `NextTest`, and a new `RouteEnv(NextEnv)` with the eleven helpers of
  `RouteTableTest`. `test_fewer_reviewers.py` imports from it and keeps its own `ROUTED`.
- `tests/conflict_env.py` took `JOB`, `BRANCH`, `GREEN`, `SEED` and the new `ConflictEnv(Env)` with six
  methods of `ResolveTest`. It defines no `setUp`. `ResolveTest` and `ProseConflictTest` inherit it and
  keep their own `setUp`. `ProseConflictTest` lost its borrowing lines and the `test_resolve.` prefix in
  six tests; it keeps its own `JOB` and `BRANCH`, equal in value to the ones in `conflict_env.py`.
- `tests/prompt_text.py` took `section`, `CONFIGS` and `brain_values`, `tests/leak_env.py` took
  `LeakBase` with `JOB` and `BRANCH`, and `tests/dashboard_page.py` took `load` with its own `SCRIPT`.
- `tests/test_repo_layout.py` parses each `tests/test_*.py` with `ast` and reports `import tests.test_x`,
  `from tests.test_x import ...` and `from tests import test_x`, one line per imported name. It ignores
  `tests.harness` and the helper modules, and the real folder passes.

Checks: `tests/same_tests.py origin/main --names` exits 0 and prints three `new` lines, all in the
layout test. Without `--names` it prints six `changed` lines, the `ProseConflictTest` tests, and no
`missing`. `python3 tests/run.py` ran 863 tests against 860 on `origin/main`, the three new ones.

## 2026-12-18: step 2 built (#312)

Step 2 moved the 112 tests of `tests/test_next.py` into eleven files and deleted it. Every method keeps
its name and body, and each class inherits `setUp` from `NextEnv` or `RouteEnv`.

- Eight stage files, each with a `<Stage>NextTest(NextEnv)` and a `<Stage>RouteTest(RouteEnv)`, next and
  route tests in that order: intake 5 and 1, spec 2 and 2, build 14 and 3, prose 8 and 2, gate 10 and 3,
  review 5 and 5, approve 4 and 2, waiting 10 and 1.
- `tests/test_cmd_next.py` has `NextNextTest` (3) and `NextRouteTest` (8), `tests/test_cmd_feedback.py`
  has `FeedbackRouteTest` (10), and `tests/test_cmd_advance.py` has `AdvanceByIdTest` (8, moved whole)
  and `AdvanceRouteTest` (6).
- The command files use the file's word where the stage would go, so one rule names every class.

Checks: `tests/same_tests.py origin/main` exits 0 and prints nothing. `python3 tests/run.py` ran 863 of
863 tests, the same count as `origin/main`.

## 2026-12-18: step 3 built (#313)

Step 3 renamed eight test files and merged twenty more into five, and moved `PreflightDashboardTest` out
of `tests/test_dashboard_server.py`. Every method keeps its name and body.

- Renamed by `git mv`: `tests/test_agent_conflict_resolver.py`, `test_agent_approver.py`,
  `test_skill_add_step.py`, `test_skill_factory.py`, `test_skill_factory_pr_body.py`,
  `test_skill_factory_pr_tour.py`, `test_repo_runner.py` and `test_config_readme.py`.
- `tests/test_preflight.py` has seven classes, `tests/test_agent_reviewers.py` five,
  `tests/test_agent_brain.py` two, `tests/test_skill_plan_epic.py` two and
  `tests/test_repo_lib_layers.py` four.
- `PreflightTest` is now `AdversarialPreflightTest`. `SKILL` stays in its split form in the two files that
  use it, and `SCRIPT` is defined once in the plan-epic file.
- The docs that name `tests/test_agents_brain.py`, `tests/test_lib_layers.py` and `tests/test_run.py` go
  to the prose-writer.

Checks: `tests/same_tests.py origin/main` exits 0 and prints nothing. `python3 tests/run.py` ran 863 of
863 tests, the same count as `origin/main`.

## 2026-12-18: step 4 built (#314)

- Three files are renamed with `git mv`: `tests/test_reviews.py` to `tests/test_stage_review_reports.py`,
  `tests/test_fewer_reviewers.py` to `tests/test_stage_review_reviewers.py` and `tests/test_fix_pass.py` to
  `tests/test_stage_gate_fix_pass.py`. The first gets a one-line docstring and nothing else changes.
- `SpecCheckTest` moved into `tests/test_stage_spec.py` with `BUILD` and `PROSE`, and `EscalatePathsTest` into
  `tests/test_stage_approve.py`. `tests/test_spec_check.py` and `tests/test_escalate.py` are gone.
- `tests/test_prose.py` is split five ways and gone. `ProseTest` is in `tests/test_stage_prose.py`,
  `ProseConflictTest` in `tests/test_stage_prose_conflict.py`, `OwnersTest` in `tests/test_cmd_owners.py`,
  `ProseStatusWordsTest` in `tests/test_agent_prose_writer.py` and `ProsePreflightTest` at the end of
  `tests/test_preflight.py`.
- `JOB`, `BRANCH` and `PR` come from `tests/stage_env.py` (`tests/conflict_env.py` for the conflict test), so
  they are not defined again. The unused `import re` was dropped, and so was the `import json` that
  `OwnersTest` never used.

Checks: `tests/same_tests.py origin/main` exits 0 and prints nothing. `python3 tests/run.py` ran 863 of
863 tests, the same count as `origin/main`.

## 2026-12-18: step 5 built (#315)

- Five files are renamed with `git mv`: `tests/test_merge.py` to `tests/test_cmd_merge.py`,
  `tests/test_sync_base.py` to `tests/test_cmd_sync_base.py`, `tests/test_route.py` to `tests/test_cmd_route.py`,
  `tests/test_pr_body.py` to `tests/test_cmd_pr_body.py` and `tests/test_brain_snapshot.py` to
  `tests/test_config_brain.py`. `QueueMergedByTest` left `tests/test_cmd_merge.py`, so that file keeps `MergeTest`.
- `tests/test_job.py` (36 tests) is split and gone. `TransitionTest` (4) is in `tests/test_cmd_advance.py` and
  `BranchNameTest` (4) in `tests/test_stage_intake.py`. The two scans of `NoMergeTest`, the scan functions and
  `GuardScanTest` (5) are `tests/test_repo_guards.py`, 7 tests. The other two `NoMergeTest` tests became
  `WaitingNoMergeTest` in `tests/test_stage_waiting.py` and `QueueNoMergeTest` in `tests/test_cmd_queue.py`.
  `ConcurrencyTest` (11 tests) and `UnsearchableJobFolderTest` (2) are in `tests/test_config_concurrency.py`. Its
  six skill-model tests and `preflight_lines` are `SkillModelsTest` at the end of `tests/test_preflight.py`.
- `tests/test_resolve.py` is gone. `ResolveTest` (36) is `tests/test_cmd_resolve_check.py` and
  `ConflictsConfigTest` (7) is `tests/test_config_conflicts.py`. The comment in
  `tests/test_agent_conflict_resolver.py` names the new file.
- `tests/test_leak_check.py` is gone. `GateLeakTest` and `MissingBrainTest` (18 together) are
  `tests/test_gate_leak.py`, `PreflightTest` (9) is `LeakPreflightTest` in `tests/test_preflight_leak.py` and
  `CommentTest` (4) is `CommentLeakTest` in `tests/test_stage_intake.py`.
- `JOB`, `BRANCH` and `ROUTED` come from `tests/stage_env.py`, so they are not defined again. The intake file
  keeps the `stage_env` `BRANCH` and takes only `LeakBase` from `tests/leak_env.py`.

Checks: `tests/same_tests.py origin/main` exits 0 and prints nothing. `python3 tests/run.py` ran 863 of
863 tests, the same count as `origin/main`. With a `gh pr merge` call added to `factory/lib/config.py`,
`test_pr_merge_only_inside_job_merge` fails.

## 2026-12-18: step 6 built (#316)

- `tests/test_repo_layout.py` has `prefix_problems(folder)`. It reports a `test_*.py` file with none of ADR 12's
  prefixes and a `test_stage_` file whose next word is not a stage. The stages are the keys of `TRANSITIONS`, read
  through `tests/harness.py`, plus `waiting`. The prefix list is one module constant.
- `factory/project.md` has a `## Tests` section that points to ADR 12.
- 4 new tests in `RepoLayoutTest`: `test_misc.py`, `test_stage_nowhere.py`, the valid names with `harness.py`, and the
  real `tests/` folder.

Checks: `tests/same_tests.py origin/main` exits 0 and prints 4 `new` lines, all in `tests/test_repo_layout.py`.
`python3 tests/run.py` ran 867 of 867 tests, 4 more than `origin/main`.

## 2026-12-18: step 7 added (follow-up to step 5)

- Step 5's spec-writer noted that `GuardScanTest` copies `factory/lib/*.py` but not `factory/lib/stages/`. The real
  scans already reach `stages/`, because `lib_modules` uses `rglob`. Only the test's temp copy leaves it out, so no
  test shows that a violation in a nested module is reported.
- Step 7 copies `factory/lib/` whole, without `__pycache__`, and adds two tests that plant a `pr merge` call and a
  forced push in the copy's `lib/stages/build.py`. The scans are not changed. The tests append to the real module, not
  a made-up file, so they also prove the copy holds the folder.
- No doc, ADR, glossary term, config or `CHANGELOG.md` change, and nothing for the owner: `tests/test_repo_guards.py`
  is on neither `protected_paths` nor `escalate_paths`. Step 6 was already merged when the row was written.
- The owner gave the number 7. `next-number.py` exits with "bad step number '0'" on this plan's step 0 row, with or
  without a number, so it can't number rows here. The script is not changed in this step.

## 2026-12-18: step 7 built (#326)

- `GuardScanTest.setUp` copies `factory/lib/` whole with `shutil.copytree`, leaving out `__pycache__`, in place of the
  `glob("*.py")` loop. The class docstring says so.
- `add_to_lib` takes an optional file name, a path inside the copied `lib/`, and defaults to `config.py`.
- 2 new tests in `GuardScanTest`: `test_pr_merge_in_a_stages_module_is_reported` and
  `test_forced_push_in_a_stages_module_is_reported` plant a violation in the copy's `lib/stages/build.py`. Each expects
  one problem that starts with `lib/stages/build.py:`. With the old `setUp` both tests error.

Checks: `tests/same_tests.py origin/main` exits 0 and prints 2 `new` lines, both in `tests/test_repo_guards.py`.
`python3 tests/run.py` ran 869 of 869 tests, 2 more than `origin/main`.

## 2026-12-20: Step 8 added, tests never reach a real repo

While job 142 (DSB-2) was in review, a reviewer checked whether the dashboard tests pass with `GIT_DIR` set.
`test_worktree_gets_main_checkout_port` in `tests/test_dashboard.py` runs `git -C <temp folder>` with the
caller's environment, and `-C` doesn't override `GIT_DIR`. So its `git init` and its empty `init` commit,
made as author `t`, landed on the owner's real `main` twice, and its `git worktree add -b job` left a `job`
branch checked out in a temp folder that was later deleted. The commits were empty, and the owner's `main`
was reset to `origin/main`. The `job` branch was deleted and the dead worktree pruned, all outside this
step.

The owner chose a fix in the suite over a rule for reviewers: a reviewer can set `GIT_DIR` again, and so can
anyone running the tests from a git hook. `tests/__init__.py` runs before any test, for both `tests/run.py`
and `python3 -m unittest tests.<module>`, so it clears the variables there, using git's own list from
`git rev-parse --local-env-vars`. The tests built on `tests/harness.py` already pass git a fresh
environment. The 11 files that call git directly keep their helpers. `main_worktree` honouring `GIT_DIR`
is right for the real dashboard, so no production code changes.

The step adds tests, which the plan's Goal otherwise rules out. It is the one exception, because it guards
the suite itself. It changes nothing on `escalate_paths`, and the owner dropped a sentence for `AGENTS.md`
so that the job can be approved without a stop at `needs-human`.

## 2026-12-20: step 8 built (#446)

- `tests/__init__.py` now removes from `os.environ`, on import, every variable that
  `git rev-parse --local-env-vars` prints. When git can't be run, exits non-zero or prints no name, it uses a
  hardcoded copy of the 15 names git 2.56 prints. The import prints nothing and changes no other variable.
- 2 new tests in `tests/test_repo_git_env.py`. `test_every_discovered_test_is_in_the_tests_package` checks that
  every test `tests/run.py` discovers has an id starting with `tests.`, so the package import runs first.
  `test_a_run_with_git_dir_set_leaves_that_repo_unchanged` makes a repo in a temp folder, runs
  `test_worktree_gets_main_checkout_port` with `GIT_DIR` set to that repo's `.git`, and checks that its `HEAD`,
  branches and worktree list are unchanged.
- With `tests/__init__.py` emptied, the sentinel failed: the temp repo gained a commit and a `job` branch. The
  package test still passed.

Checks: `tests/same_tests.py origin/main` exits 0 and prints 2 `new` lines, both in `tests/test_repo_git_env.py`.
`python3 tests/run.py` ran 1111 of 1111 tests.

## 2026-12-21: Step 8a added, test helpers clean their own git env

Step 8 (#446) clears git's repo-location variables when the `tests` package is imported. Its reviewers
found three gaps, grouped here because fixing one changes the others.

- **Direct runs leak.** `python3 tests/test_installer.py` never imports the package, and line 427 runs
  `git add -f` with the caller's environment. The adversarial reviewer staged two files in the repo
  `GIT_DIR` named this way, on `origin/main` too. Nine places in eight files run git with the caller's
  environment or hand a copy of `os.environ` to a subprocess. They now use `clean_env()` from a new
  helper module, `tests/git_env.py`, which also holds the list `tests/__init__.py` clears. Importing it
  as `tests.git_env` means a direct run either loads the package or fails at import.
  `tests/harness.py` already builds its environment from scratch, and `tests/same_tests.py` is meant to
  read the real repo, so neither changes.
- **The sentinel loses its target.** Once the dashboard helper is clean, step 8's sentinel would pass
  without testing anything. It now runs a fixture whose only job is to leak, `tests/git_leak_fixture.py`,
  and fails unless the child prints `Ran 1 test`. The name avoids `leak_`, taken by `tests/leak_env.py`.
- **`GIT_COMMON_DIR` goes untested.** The sentinel runs the fixture twice, once with only `GIT_DIR` and
  once with only `GIT_COMMON_DIR`, so clearing one of them alone fails.

The plan review changed four details. `tests/test_installer.py` line 427 takes the isolated `self.env`
that line 54 builds, not a bare `clean_env()`, so the developer's global git config stays out, and line
560 already does this. The fixture commits with its own name and email, so it can't fail quietly on a
host where git can't guess one and let the `GIT_COMMON_DIR` check pass without testing anything. The
grep check uses separate `-e` patterns, which BSD grep reads the same way, and skips
`mock.patch.dict(os.environ, ...)`. The fake `gh` script in `tests/harness.py` is exempt from the
`env=` check, because it runs under the environment harness builds.

`next-number.py` refuses this plan because of its step 0, so the owner gave the number, 8a, and the row
was placed after step 8 by hand.

## 2026-12-21: step 8a built (#456)

- New `tests/git_env.py` holds `LOCAL_ENV_VARS` and `local_env_vars()`, moved unchanged from
  `tests/__init__.py`, and `clean_env(**extra)`, a copy of `os.environ` without those variables, updated with
  `extra`. `tests/__init__.py` imports `local_env_vars` from it and still clears the variables on import.
- The nine caller sites in eight files build their environment with `clean_env()` and keep every key they set.
  `tests/test_installer.py` line 427 passes `env=self.env`. `tests/harness.py` and `tests/same_tests.py` are
  unchanged.
- New `tests/git_leak_fixture.py`, which discovery skips, has one test that runs `git init`, `git commit` and
  `git branch` in a temp folder with the inherited environment.
- The sentinel, renamed `test_a_run_with_git_dir_or_git_common_dir_set_leaves_that_repo_unchanged`, runs that
  fixture twice, once with only `GIT_DIR` and once with only `GIT_COMMON_DIR`. Each run must print
  `Ran 1 test` and exit 0. A failed import also prints `Ran 1 test`, so the exit code check is what catches a
  renamed fixture.
- With git 2.56, a leaked `GIT_COMMON_DIR` writes the fixture's commit into the target's objects but keeps
  the branch ref in the temp folder's own `.git`, so `HEAD`, branches and the worktree list stay the same.
  The sentinel therefore also compares the target's object list.
- Mutation results. With the clearing loop removed, the sentinel failed in both runs. With only
  `GIT_COMMON_DIR` skipped, the `GIT_COMMON_DIR` run failed on a new object. With the fixture renamed, both
  runs failed with exit code 1.

Checks: `python3 tests/run.py` with `GIT_DIR` set to a temp repo ran 1155 of 1155 tests and left that repo
unchanged. `tests/same_tests.py origin/main` reports the three caller tests whose bodies changed, and the
sentinel as missing under its old name and new under its new one.

Review: the mutant reviewer found that `clean_env()` could stop dropping the variables without any test failing,
since `tests/__init__.py` has already cleared them. A new test in `tests/test_repo_git_env.py` sets `GIT_DIR` and
`GIT_COMMON_DIR` after import and checks that `clean_env(FOO="1")` drops both and leaves `os.environ` alone.
