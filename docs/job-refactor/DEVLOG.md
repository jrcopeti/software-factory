# Job refactor: devlog

## 2026-12-17: Job refactor planned (steps 0 to 9)

`factory/bin/job` had grown to 2,224 lines and changed in 86 commits since 2026-12-01 (3,059 lines
added, 835 removed). The owner found it hard to build on and hard to review, and asked for smaller
modules, fewer tangled parts, and whether to move to Python.

The research found there is nothing to migrate: `job` and every script beside it are already
Python 3 with only the standard library. Reading the file and its call graph found the real
problems. Each stage's rules are written twice, in `advance` (210 lines) and `stage_route` (135
lines). `save` works only through the module lists `_moves` and `_renames` that `advance` fills.
Any function calls `gh`, `git` and `CONFIG` directly. Conflict resolution, the brain pin and the
cost count share the file with the state machine. `gate` writes `events.jsonl` and reads `job.json`
itself, `preflight` and `job` each keep a copy of `MODEL_NAME`, and `factory/bin/route` shells out
to `job` twice for a table lookup, through a `job agents` command nothing else calls.

The first module map had import cycles. `owners` and `reviews` both needed the git-diff helpers, so
those became a leaf module, `paths`. The conflict code split in two: the text merging is pure, and
`sync-base` and `resolve-check` call `advance`, so they sit above the stages. That fixed the order
of the steps too: a module can't import from the `job` script, so the moves go bottom-up.

The grill settled these. The modules live in a `factory/lib/` package and `factory/bin/` keeps only
executables. Steps 1 to 6 only move code, with the tests unedited as the check: about 8,900 test
lines drive `job` as a subprocess with a fake `gh`. Step 7 puts each stage's route and move in one
module, as plain functions looked up in a dict, and ADR 9 stands. Step 8 folds `route` into
`job route`. Step 9 makes `store` the one owner of the job files and `config` the one reader of
`config.json`. `gh` and `git` are not injected, and the large test files are not split here. The
steps run one at a time, in order. The owner put the release on hold.

Three things came up while writing the plan. `factory/checks.sh` is a protected path, so the owner
adds `factory/lib/` to its syntax loop before step 0. A `config` module was added to the map as a
leaf, so the paths and `CONFIG` have one home from step 0 on. And a new test,
`tests/test_lib_layers.py`, holds the import order and the 400-line cap, so the shape is checked by
a script and not by a reviewer's eye.

ADR 10 records the layout, and the glossary gains Move. Both are in the plan PR.

The plan's code review found thirteen things, all fixed before the PR opened. The stage sets
(`TRANSITIONS`, `TERMINAL`, `PARKED`, `WAITING`) go to `store` in step 2, because `running` reads
them. `leakcheck` comes before `tools` in the order, because `leak_refusal` calls it. `config`
indexes no key, so `preflight` can import it with a broken `config.json`; the names that index one
(`LABELS`, `BASE`, `CONCURRENCY`, `BRANCH_TYPES`) go to `tools`. Step 0 widens the two guard tests
in `tests/test_job.py` to `factory/lib/`, or they would pass on nothing once the code moved. Step 7
got a `shared` module below the stage modules and a `machine` module above them, to keep them out
of an import cycle. Step 9 keeps `preflight`'s warning for a `job.json` it can't read, leaves the
`job` help text alone and leaves `dashboard` out. #138's cutoff moved to before step 0.

## 2026-12-17: step 0 built (#283)

`factory/lib/` now exists. `checkskey.py` and `leakcheck.py` moved into it byte for byte, and the
new `factory/lib/config.py` holds `REPO`, `FACTORY`, `JOBS`, `BIN`, `CONFIG`, `MARKER` and
`MODEL_NAME`, taken out of `factory/bin/job`. `job`, `gate` and `preflight` put `factory/` first on
`sys.path` and import from `lib`. `preflight` still imports `leakcheck` inside `brain_leaks`,
because `tests/test_config_literals.py` execs it from source. `manifest.json` lists the four
`factory/lib/` files, and an installer test shows `software-factory update` moving the two modules.

The harness copies `factory/lib/*.py` into its temp repo and finds `TRANSITIONS` in `job` or in
`lib`. The merge guard and the force and rebase guard in `tests/test_job.py` are now functions that
take a `factory` folder and scan `factory/lib/` too. The merge guard allows a single `cmd_merge`
across all scanned files, so a second one in a `lib` module can't carry a merge call past it. New
tests run both guards on a temp copy with a merge call, a second `cmd_merge`, a forced push and a
`rebase` added to a `lib` module, and each is reported. `tests/test_lib_layers.py` holds ADR 10's
order, reads the modules with `ast`, and has its own tests for a backwards import, an unknown `lib`
name, a 401-line module and a 400-line one that passes.

Found on the way: the `MODEL_NAME` comments in `config.py` and `preflight` now name each other's
file, and `templates/config.json`'s `escalate_paths` and the profile's security hot spots still
name only `factory/bin/`, which the spec left to the owner.

Review found that the 400-line cap counted a form feed as a line break, so a 400-line module holding
one was reported as 401. The check now splits on newlines only, and the 400-line test holds a form
feed.

Review also found that the shipped `escalate_paths` default (`factory/bin/*`) stopped covering the
moved modules, so in an installed repo a job PR that edited them could merge without the owner. The
owner widened the step: `templates/config.json` now lists `factory/lib/*` beside `factory/bin/*`,
and `factory/project.md` names `factory/lib/` in its security hot spot and approver escalation
lines. The README Configuration table goes to the prose-writer.

The next review found that `software-factory update` never edits an installed repo's
`factory/config.json`, so the new default doesn't reach one. The changelog's Upgrading list now
tells the owner to add `factory/lib/*` there by hand.

A later review found that a repo whose `.gitignore` has `lib/`, as GitHub's Python template does,
never commits `factory/lib/`, so a fresh clone's `job` fails on import. The Upgrading list now says
to add `!/factory/lib/`. The installer doesn't check for it, so new installs are still exposed.

## 2026-12-17: step 0a added (the installer refuses ignored files)

Step 0's review found that a target repo whose `.gitignore` has `lib/` never commits `factory/lib/`,
so `job`, `gate` and `preflight` fail on import in a fresh clone. The changelog line from #283 helps
only the people who read it. `factory/bin/` has the same problem in a repo that ignores `bin/`. Step
0a makes the installer check.

The owner settled these in one round:

- `install` and `update` refuse and change nothing, as they do over a file they would overwrite.
  Adding the un-ignore lines for the user was rejected, because it edits their rules and has no
  effect when all of `factory/` is ignored. A warning was rejected as easy to miss.
- The check covers every installed file, so an ignored `.claude/` is caught too.
- `doctor` reports ignored files, for the repos that already have the problem.
- A file git already tracks passes. When `git check-ignore` fails, the installer refuses.
- Changing the installer's output is an accepted exception to the plan's Goal.

A scratch repo showed that `git check-ignore` answers for files that don't exist yet, so the check
can run before any write, and that it skips tracked files.

The plan's code review found two things, both fixed in the row. A folder line such as
`!/factory/lib/` does nothing against a file pattern such as `*.py`, so the printed fix must suit
the rule. And `git check-ignore -v` also prints files that a `!` rule lets through, with exit 0, so
the check must not count those as ignored.

The number was placed by hand. `next-number.py` accepts numbers from 1 up, so it stops on this
plan's step 0 row. That bug is not part of step 0a.

## 2026-12-17: step 0a built (#289)

`install` and `update` in `bin/software-factory` now pass every file they would leave in the target
to one `git check-ignore -v -z --stdin` call, after the older refusals and before the first output
line or write. An ignored file stops them with nothing changed, and so does a failing
`git check-ignore`. `doctor` runs the same check over the recorded files, the profile files and the
record, and prints the same fix.

The fix comes from the rule's text. A name pattern such as `lib/` or `*.py` gets a `!` line for the
target's root `.gitignore`. A rule with a `/` inside it, a rule that matches `factory` or `.claude`,
and a rule in a nested `.gitignore` are named for removal. `git rev-parse --show-prefix` tells a
nested `.gitignore` from one above a target that is a subfolder of its repo.

Found on the way: a name pattern can match at two levels, as `*-*` does with
`.claude/skills/add-step/` and `next-number.py` inside it. A line for the first level alone left the
next run refusing with the same line again, so the installer prints one line per level that matches.

The new tests in `tests/test_installer.py` cover each refusal and fix. Two of them install the real
manifest with the printed lines added, clone the commit and run `job summary` there. Every installer
test now runs without the developer's own git config and global ignore file, which the new check
would otherwise read.

Review found `!` lines that did nothing and were printed again on every run: for name patterns where
git and `fnmatch` can disagree (letter case under `core.ignorecase`, and classes such as `[^y]`),
and for a target whose `.gitignore` is a symlink, which git doesn't read. Those rules are now named
for removal, and a rule that has to go for one file gets no `!` lines for the others. Review also
found that a target with `.claude` as a submodule is refused, because `git check-ignore` fails
there. The step says to refuse on any failure, so it still does, and git's own error line is now
printed.

The next review found the same useless `!` line when the rule ignores the target's own folder, as
`lib/` does for a target in `lib/` of a bigger repo. The rule is now matched against the folders
above the target too, and named for removal.

The last review found that a `!` line for a file pattern can let through more than the installed
files: `!/factory/*j*` also brings back `factory/jobs/`, and `!/factory/lib/_*` brings back
`__pycache__/`. The owner decided that such a rule is named for removal too.

## 2026-12-17: step 1 built (#295)

The leaf helpers left `factory/bin/job` for three new modules, each function and class body
unchanged. `factory/lib/tools.py` holds the `gh` and `git` calls, `Refused` and `ToolFailed`,
`die`, `now`, `require`, `quote`, the comment, label and leak-check helpers, `pr_state`,
`scan_refusal`, and the `LABELS`, `BASE`, `CONCURRENCY` and `BRANCH_TYPES` constants. The
`_operator` cache went with `operator`, its one user. `factory/lib/reports.py` holds the Markdown
readers (`first_line`, `header`, `section`, `section_in`, `unfenced`) and imports nothing from
`lib`. `factory/lib/paths.py` holds `changed_paths`, `matching`, `path_matches`, `round_base`,
`not_from_base` and `segments_match`, and imports only `config` and `tools`.

`job` imports every moved name back with one `from lib.<module> import` line per module, so its
call sites and `except Refused` clauses are untouched, and it no longer imports `leakcheck`.
`manifest.json` lists the three files. An AST comparison against `origin/main` found every moved
body unchanged, `job --help` prints the same text, `tests/` is unchanged, and the full test suite
passes.

## 2026-12-17: step 2 built (#296)

The job-file layer left `factory/bin/job` for `factory/lib/store.py`: `job_dir`, `load`, `save`,
`last_move_into`, `all_jobs`, `running`, `check_concurrency`, `check_conflicts`, `require_slot`,
`resolve` and `round_dir`, with `TRANSITIONS`, `TERMINAL`, `PARKED`, `WAITING` and the private
`_locks`, `_moves` and `_renames`. `advance` now calls the two new functions, `record_move` and
`rename_after_save`, where it appended to the lists. `manifest.json` lists the file.

An AST comparison against `origin/main` found every moved body and value unchanged, `job --help`
prints the same text and `tests/` is unchanged. The build found two guard tests in
`tests/test_job.py` that fail: they patch `factory/bin/job` to switch off the slot and concurrency
checks, and those lines are now in `store.py`. Passing them needs a test change, which the step
rules out, so the build stopped for the owner to decide.

The owner allowed one test change, for steps 2 to 6: `patch_job` in `tests/harness.py` now
searches `factory/bin/job` and `factory/lib/` for the text and edits the one file that has it,
and fails when none or more than one does. The two guard tests are unchanged. `PLAN.md` records
the exception.

## 2026-12-17: step 3 built (#298)

Four groups of code left `factory/bin/job` for new modules in `factory/lib/`. `issue.py` holds
`fetch_issue`, `write_issue_md` and `replied_since_question`. `cost.py` holds `transcripts_dir`,
`prompt_text`, `cost_usd` and `elapsed`. `brain.py` holds `brain_warn`, `brain_root`,
`brain_commit`, `brain_file_problem`, `pin_brain`, `brain_drift` and `cmd_brain_add`, with
`BRAIN_TIMEOUT`. `conflicts.py` holds `Unresolvable`, `conflict_hunks`, `resolve_appends`,
`step_order`, `resolve_rows`, `fence`, `count_conflicted_lines` and `count_marker_lines`, with
`STEP_ROW`, `STEP_NUMBER` and the four `*_MARKER` regexes, and imports only `re`.

`RESOLVABLE` and `MARKER_LINE` stayed in `job` with `resolve_conflicts`, their only user, which
moves in step 6. `check_resolution` now imports the marker regexes it reads from `lib.conflicts`.
`job` imports the names it still uses back and drops the imports it no longer needs. `manifest.json`
lists the four files.

An AST comparison against `origin/main` found every moved body and value unchanged, `job --help`
prints the same text and `tests/` is unchanged.

The code review found that `docs/threat-model.md` still placed the brain pin and the `issue.md`
write in `factory/bin/job`, so it now names `factory/lib/brain.py` and `factory/lib/issue.py`.

## 2026-12-17: step 4 built (#300)

The review and owners code left `factory/bin/job` for two new modules in `factory/lib/`.
`reviews.py` holds `reviewers`, `round_reviewers`, `pick_reviewers`, `missing_reviews`,
`findings_heading`, `review_findings`, `review_tags`, `head_moved`, `review_target`,
`review_problem`, `malformed_reviews`, `check_reviews_done`, `last_pass`, `fix_pin`,
`max_fix_passes`, `fix_target`, `fix_prompt`, `is_rerun` and `start_rerun`. `owners.py` holds
`check_path`, `spec_owners`, `check_spec_brief`, `check_spec_criteria`, `check_owners_state`,
`write_brief_add`, `check_owners_route`, `unticked`, `require_ticked`, `start_prose`,
`prose_work`, `no_owners` and `round_prose_files`, and `CRITERION` and `TICK` went with `unticked`,
their only user. `owners` imports `reviews`, never the other way.

`job` imports back the names it still calls and no longer imports `checkskey`, `FACTORY`,
`not_from_base`, `section_in` or `unfenced`. `manifest.json` lists both files. An AST comparison
against `origin/main` found every moved body and value unchanged, `job --help` prints the same text
and `tests/` is unchanged.

## 2026-12-17: step 5 built (#301)

The stage code left `factory/bin/job` for the new `factory/lib/stages.py`, moved whole: `sync`,
`escalate`, `next_round`, `require_legal`, `advance`, `pushed_refusal`, `open_pr`,
`check_build_ready`, `check_prose_ready`, `check_spec_ready`, `builder_ran`, `earlier_round_files`,
`written_this_round`, `build_prompt`, `stage_route`, `route_next`, `exempt`, `route_target`,
`hand_to_owner`, `checks_state`, `checks_green` and `slugify`. No constant went with them:
`RESOLVABLE` and `MARKER_LINE` stay in `job` with their users.

`job` imports back the names it still calls and drops the imports it no longer uses.
`tests/test_lib_layers.py` has one named exception until step 7: `stages` may pass 400 lines, and
the import order still applies to it, which a new test shows. `manifest.json` lists the file.

An AST comparison against `origin/main` found every moved function unchanged, the `job` docstring
that `job --help` prints is the same, and `git diff origin/main --stat -- tests` lists only the
layer test.

## 2026-12-17: step 6 built (#302)

The rest of the code left `factory/bin/job` for two new modules. `factory/lib/syncbase.py` holds
`SmallConflict`, `conflicted_lines`, `is_small_conflict`, `resolve_conflicts`, `sync_with_base`,
`cmd_sync_base`, `resolve_refused`, `check_resolution` and `cmd_resolve_check`, with `RESOLVABLE`
and `MARKER_LINE` beside their only user. `factory/lib/commands.py` holds `cmd_owners`,
`cmd_brief_add`, `cmd_create`, `cmd_queue`, `cmd_feedback`, `cmd_reject`, `cmd_pr_body`,
`cmd_merge`, `cmd_agents` and `cmd_summary`, plus the new `cmd_advance`, `cmd_next` and
`cmd_sync`, which take over the three branches `main` ran inline.

`job` keeps its docstring, the argument checks, the dispatch and the two exception handlers, in 96
lines with `main` as its only function. `manifest.json` lists both files.

An AST comparison against `origin/main` found every moved function, class and constant unchanged,
`job --help` prints the same text and `git diff origin/main --stat -- tests` prints nothing.

## 2026-12-17: step 7 built (#303)

`factory/lib/stages.py` became the package `factory/lib/stages/`. `shared` holds `sync`,
`escalate`, `next_round`, `pushed_refusal`, `earlier_round_files`, `written_this_round`,
`build_prompt` and `slugify`. `intake` holds `check_spec_ready`, `build` holds
`check_build_ready`, `open_pr` and `builder_ran`, and `prose` holds `check_prose_ready`. Each
stage module and `waiting` has `route` and `move`, the blocks of the old `stage_route` and
`advance`. `machine` holds the `STAGES` dict, `require_legal`, `advance`, `route_next`, `exempt`,
`route_target` and `hand_to_owner`. `checks_state` and `checks_green` went to `commands`, their
only user.

`hand_to_owner` stays in `machine` because it calls `advance`, which `shared` can't import. The
`approved` to `needs-human` branch stays in `advance` beside the `merged` one: it is the only
branch that uses `why`, so every `move` keeps the signature `(job, to)`. `tests/harness.py`
changed only to copy the subfolders of `factory/lib/`. With the owner's approval, the expected
list in `test_file_pattern_fix_survives_a_clone` (`tests/test_installer.py`) gained
`!/factory/lib/stages/*.py`, because `!/factory/lib/*.py` does not reach the new folder.

An AST comparison against `origin/main` found every moved function unchanged, and every branch of
`advance` and `stage_route` in its module, with `stage` renamed to `to` inside the moves. The
existing behaviour tests are unedited.

## 2026-12-17: step 8 built (#304)

`factory/bin/route` and `job agents` are gone. `job route <job>` is `cmd_route` in
`factory/lib/commands.py`, which syncs the job, looks up intake's risk and surfaces in `routing`
and `surface_reviewers`, records the agent set and prints it. The four refusals keep their text and
order, and a refused call saves nothing, where the old script's `job sync` saved first. The only
output change in a refusal is the prefix, `route:` to `job:`.

`factory/bin/job`, `factory/lib/stages/intake.py`, `manifest.json`, the factory skill, the glossary
and the changelog name the new command. `tests/harness.py`'s `route` helper and `tests/test_next.py`
call it, and `tests/test_route.py` gained tests for the printed line, a rejected intake, a missing
`intake.md` and the removed `job agents`.

## 2026-12-18: step 9 built (#305)

`factory/bin/gate` and `factory/bin/preflight` now go through `factory/lib/store.py` for the job
files and `factory/lib/config.py` for `config.json`. `store` gained `read`, `append_event`,
`read_events` and `job_ids`. `save` and `load` use the first two, the scripts use `read`,
`append_event` and `job_ids`, and preflight's second `MODEL_NAME` rule is gone. preflight imports
`store` inside `pinning_jobs`, so its
other checks still print when the config lacks a key `lib.tools` indexes.

`append_event` takes several events, so `save` still logs all its moves in one write. No behaviour
changes, and the gate tests are unedited. `docs/threat-model.md` needed no change, because it doesn't
name the gate's writes.

Review found that the lazy import in preflight only delayed the crash on a config without one of
those keys. `store` now imports `lib.tools` inside the functions that use it, so importing it in
`gate` or `preflight` needs none of them. `job_ids` globs, as preflight did before, and `all_jobs`
keeps its own `iterdir` and `exists` listing, as `job` did before, because the two treat a job folder
that can't be searched differently. `job` raises `PermissionError` below Python 3.14 and passes over
the folder from 3.14 on. preflight warns on 3.12 and passes over it on the other versions from 3.9
to 3.15. `reviews.last_pass` reads events through `read_events`.

## 2026-12-18: step 9a added

Step 9a follows step 9 (#305). Its review found that from Python 3.14 the slot check passes over a
running job whose folder can't be searched, so a second job can start. `main` had this before the
step. Below 3.14 `job` raises `PermissionError` there, which ends in a traceback. Step 9a makes both
behaviours the same one-line refusal.

Decided with the owner:

- `job` refuses on every version instead of counting or skipping the job, because it can't know the
  job's stage.
- `preflight` only warns, as for a broken `job.json`. It doesn't hold the brain back for that job:
  agents already read the live brain and are warned when it moved past the pin.
- A broken `job.json` and the dashboard stay out.
- The plan's "Done when" and the release note now name 9a, so the epic isn't finished without it.

## 2026-12-18: step 9a built (#308)

One helper in `store` checks for a `job.json` with `stat`, so it behaves the same on every Python version. It says
"no" for a missing file, a stray file or a symlink loop, and raises `PermissionError` for a folder that can't be searched.
`all_jobs` and `load` turn that into a one-line refusal that names `factory/jobs/<id>` and `chmod u+rwx`, so every
`job` command that lists or looks up jobs refuses, with no traceback. `job_ids` now returns such a folder too, so
`preflight` prints its existing "could not read `<job>/job.json`" warning and carries on. `preflight` itself is
unchanged. The review found that a `job.json` symlink loop made the first version crash, where `exists()` had
skipped it, so the helper now answers "no" for any error but `PermissionError`.
