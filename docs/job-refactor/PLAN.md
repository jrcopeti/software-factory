# Job refactor: `job` becomes a thin CLI over small modules

**Goal:** split the 2,224-line `factory/bin/job` into small modules in `factory/lib/`, with imports
that point one way, so each part can be built and reviewed alone. No command, output or file format
changes, except that `factory/bin/route` becomes `job route` and `job agents` goes.

**Done when:** steps 0 to 9 are merged, `wc -l factory/bin/job` prints less than 100, and
`tests/test_lib_layers.py` passes: no module in `factory/lib/` is over 400 lines and no import
points against the order in ADR 10.

## Decisions

- **`job` is a thin CLI over `factory/lib/`** ([ADR 10](../adr/0010-job-is-a-thin-cli-over-factory-lib.md)).
  The ADR has the module order and the per-stage layout.
- **No language migration.** `job`, `gate`, `preflight`, `route`, `dashboard` and the installer are
  already Python 3.10+ with only the standard library, and they stay that way.
- **`factory/bin/` holds only executables.** The modules live in the `factory/lib/` package.
  `checkskey.py` and `leakcheck.py` move there too.
- **Steps 1 to 6 change no behaviour and no existing test.** CLI output, exit codes, the `job.json`
  and `events.jsonl` formats and every command name stay the same. A function moves with its body
  unchanged, apart from its imports and the few new functions a row names. The one test file they
  touch is `tests/test_lib_layers.py`, in step 5. A behaviour change, however small, is its own
  step.
- **A constant moves with its only user.** A module-level constant, regex or private variable that
  one function uses goes to that function's module, even when the row doesn't name it.
- **The order is bottom-up.** A module in `factory/lib/` can't import from the `job` script, so
  code that calls `advance` moves only after `advance` has moved.
- **Each stage's route and move live in one module** (step 7): a plain module per stage with
  `route(job)` and `move(job, to)`, looked up in a dict. No `Stage` class. ADR 9 stands: `job next`
  is the only route and `advance` checks each move.
- **`factory/bin/route` becomes `job route <id>`** (step 8) and `job agents` goes, since only
  `route` called it.
- **`store` is the one owner of `job.json` and `events.jsonl`** (step 9). `gate` and `preflight` go
  through it and read `config.json` through `config`.
- **No new test seams.** `gh` and `git` are not passed in as parameters. The tests keep the fake
  `gh` on PATH. A pure module may get direct unit tests, and none are required.
- **The existing tests stay as they are.** Splitting `tests/test_next.py` and the other large test
  files is not part of this epic: they are the net that makes the moves safe.
- **Each step runs alone, in order.** Every step changes `factory/bin/job`, so no other job that
  touches it is in flight while a step runs. #138 merges before step 0 is queued, or waits until
  step 9 is merged.
- **The release is on hold.** No step tags one.

## Steps

| # | Step | Description | Done when | Not done | Status |
|---|---|---|---|---|---|
| 0 | Scaffolding | (a) **package**: create `factory/lib/` with an empty `__init__.py`, and move `factory/bin/checkskey.py` and `factory/bin/leakcheck.py` into it unchanged. `job`, `gate` and `preflight` put `factory/` first on `sys.path` and import them from `lib`<br>(b) **config module**: new `factory/lib/config.py` with `REPO`, `FACTORY`, `JOBS`, `BIN`, `CONFIG`, `MARKER` and `MODEL_NAME`, moved from `factory/bin/job`, which imports them. It reads `config.json` and indexes no key, so importing it never fails on a missing one<br>(c) **harness**: `tests/harness.py` and the script loop in `tests/test_job.py` copy `factory/lib/*.py` into the temp repo beside `factory/bin/`, without `__pycache__`. The harness reads `TRANSITIONS` from whichever of `factory/bin/job` and `factory/lib/**/*.py` assigns it<br>(d) **manifest**: `manifest.json` lists the `factory/lib/` files and drops the two moved ones<br>(e) **layer test**: new `tests/test_lib_layers.py` holds ADR 10's module order and fails when a `factory/lib/` module imports one later in the order, imports a name not in the order, or is over 400 lines<br>(f) **guard tests**: the two tests in `tests/test_job.py` that look for `pr merge` outside `cmd_merge` and for `rebase` and forced pushes also scan `factory/lib/**/*.py`, and find `cmd_merge` in whichever file defines it. The `MODEL_NAME` test in `tests/test_resolve.py` reads the rule from `factory/lib/config.py` and `factory/bin/preflight`<br>(g) **docs**: `docs/threat-model.md` names the moved files by their new paths | (a) `ls factory/bin/*.py` finds no file<br>(b) `grep -n "^CONFIG = " factory/bin/job` prints nothing<br>(c) a test installs from a manifest that lists the two files under `factory/bin/`, updates to this one, and finds them under `factory/lib/` only<br>(d) a test gives `tests/test_lib_layers.py` a module that imports against the order and one of 401 lines, and each fails<br>(e) with a `gh pr merge` call or a forced push added to a module in `factory/lib/`, the matching guard test in `tests/test_job.py` fails<br>(f) `bash factory/checks.sh` passes | | done 2026-12-17 (#283) |
| 1 | Leaves | (a) **tools**: move `Refused`, `ToolFailed`, `die`, `now`, `run`, `gh`, `gh_json`, `operator`, `git`, `quote`, `comment`, `label`, `leak_refusal`, `require`, `pr_state` and `scan_refusal` from `factory/bin/job` to `factory/lib/tools.py`, bodies unchanged, with `LABELS`, `BASE`, `CONCURRENCY` and `BRANCH_TYPES`. `tools` imports `config` and `leakcheck`<br>(b) **reports**: move `first_line`, `header`, `section`, `section_in` and `unfenced` to `factory/lib/reports.py`<br>(c) **paths**: move `changed_paths`, `matching`, `path_matches`, `round_base`, `not_from_base` and `segments_match` to `factory/lib/paths.py`<br>(d) **manifest**: list the three files in `manifest.json` | (a) `grep -n -E "^def (run\|gh\|git\|header\|section\|changed_paths\|matching)\(" factory/bin/job` prints nothing<br>(b) `git diff origin/main --stat -- tests` prints nothing<br>(c) `bash factory/checks.sh` passes | | todo |
| 2 | Store | (a) **store**: move `job_dir`, `load`, `save`, `last_move_into`, `all_jobs`, `running`, `check_concurrency`, `check_conflicts`, `require_slot`, `resolve` and `round_dir` to `factory/lib/store.py`, with `TRANSITIONS`, `TERMINAL`, `PARKED` and `WAITING`, which `running` reads<br>(b) **private state**: `_locks`, `_moves` and `_renames` move with them and no other module reads them. `store` gains `record_move(job, old, new)` and `rename_after_save(job, src, dst)`, and `advance` calls those where it appends to the lists today<br>(c) **manifest**: list the file in `manifest.json` | (a) `grep -n -e _moves -e _renames -e _locks factory/bin/job` prints nothing<br>(b) `grep -rn -e _moves -e _renames -e _locks factory/lib --include="*.py" -l` prints only `factory/lib/store.py`<br>(c) `git diff origin/main --stat -- tests` prints nothing<br>(d) `bash factory/checks.sh` passes | | todo |
| 3 | Side modules | (a) **issue**: move `fetch_issue`, `write_issue_md` and `replied_since_question` to `factory/lib/issue.py`<br>(b) **cost**: move `transcripts_dir`, `prompt_text`, `cost_usd` and `elapsed` to `factory/lib/cost.py`<br>(c) **brain**: move `brain_warn`, `brain_root`, `brain_commit`, `brain_file_problem`, `pin_brain`, `brain_drift` and `cmd_brain_add` to `factory/lib/brain.py`<br>(d) **conflicts**: move the conflict text functions to `factory/lib/conflicts.py`: `Unresolvable`, `conflict_hunks`, `resolve_appends`, `step_order`, `resolve_rows`, `fence`, `count_conflicted_lines`, `count_marker_lines` and their regexes. The module imports nothing from `lib` and calls neither `git` nor `gh`<br>(e) **manifest**: list the four files in `manifest.json` | (a) `grep -n -E "^def (cost_usd\|pin_brain\|write_issue_md\|resolve_rows)\(" factory/bin/job` prints nothing<br>(b) `grep -n -e "^from lib" -e "^import lib" -e subprocess factory/lib/conflicts.py` prints nothing<br>(c) `git diff origin/main --stat -- tests` prints nothing<br>(d) `bash factory/checks.sh` passes | | todo |
| 4 | Reviews and owners | (a) **reviews**: move `reviewers`, `round_reviewers`, `pick_reviewers`, `missing_reviews`, `findings_heading`, `review_findings`, `review_tags`, `head_moved`, `review_target`, `review_problem`, `malformed_reviews`, `check_reviews_done`, `last_pass`, `fix_pin`, `max_fix_passes`, `fix_target`, `fix_prompt`, `is_rerun` and `start_rerun` to `factory/lib/reviews.py`<br>(b) **owners**: move `check_path`, `spec_owners`, `check_spec_brief`, `check_spec_criteria`, `check_owners_state`, `write_brief_add`, `check_owners_route`, `unticked`, `require_ticked`, `start_prose`, `prose_work`, `no_owners` and `round_prose_files` to `factory/lib/owners.py`. `owners` imports `reviews`, never the other way<br>(c) **manifest**: list the two files in `manifest.json` | (a) `grep -n -E "^def (pick_reviewers\|review_target\|fix_target\|spec_owners\|prose_work)\(" factory/bin/job` prints nothing<br>(b) `grep -n owners factory/lib/reviews.py` prints no import line<br>(c) `git diff origin/main --stat -- tests` prints nothing<br>(d) `bash factory/checks.sh` passes | | todo |
| 5 | Stages, moved whole | (a) **stages**: move `sync`, `escalate`, `next_round`, `require_legal`, `advance`, `pushed_refusal`, `open_pr`, `check_build_ready`, `check_prose_ready`, `check_spec_ready`, `builder_ran`, `earlier_round_files`, `written_this_round`, `build_prompt`, `stage_route`, `route_next`, `exempt`, `route_target`, `hand_to_owner`, `checks_state`, `checks_green` and `slugify` to `factory/lib/stages.py`, bodies unchanged. The file may pass 400 lines until step 7, so `tests/test_lib_layers.py` gets one named exception for it<br>(b) **manifest**: list the file in `manifest.json` | (a) `grep -n -E "^def (advance\|stage_route\|route_next\|sync)\(" factory/bin/job` prints nothing<br>(b) `git diff origin/main --stat -- tests` lists only `tests/test_lib_layers.py`<br>(c) `bash factory/checks.sh` passes | | todo |
| 6 | Commands | (a) **syncbase**: move `SmallConflict`, `conflicted_lines`, `is_small_conflict`, `resolve_conflicts`, `sync_with_base`, `cmd_sync_base`, `resolve_refused`, `check_resolution` and `cmd_resolve_check` to `factory/lib/syncbase.py`<br>(b) **commands**: move `cmd_owners`, `cmd_brief_add`, `cmd_create`, `cmd_queue`, `cmd_feedback`, `cmd_reject`, `cmd_pr_body`, `cmd_merge`, `cmd_agents` and `cmd_summary` to `factory/lib/commands.py`, with new `cmd_advance`, `cmd_next` and `cmd_sync` holding the bodies those three commands have inline in `main` today<br>(c) **job**: `factory/bin/job` keeps its usage text, the argument checks and the dispatch from a command to its function, and defines no other function<br>(d) **manifest**: list the two files in `manifest.json` | (a) `wc -l factory/bin/job` prints less than 100<br>(b) `grep -c "^def " factory/bin/job` prints 1<br>(c) `job --help` prints the same text as on `origin/main`<br>(d) `git diff origin/main --stat -- tests` prints nothing<br>(e) `bash factory/checks.sh` passes | | todo |
| 7 | One module per stage | (a) **package**: `factory/lib/stages.py` becomes the package `factory/lib/stages/`, with an empty `__init__.py`, one module per stage (`intake`, `spec`, `build`, `prose`, `gate`, `review`, `approve`), `waiting` for `needs-info`, `needs-human` and `approved`, `shared` below them and `machine` above them<br>(b) **route and move**: each stage module has `route(job)`, holding that stage's branch of `stage_route`, and `move(job, to)`, holding that stage's branches of `advance`, with the readiness checks only that stage uses. A dict maps each stage to its module<br>(c) **shared**: `stages/shared.py` holds what more than one stage module calls (`sync`, `escalate`, `next_round`, `hand_to_owner` and the like) and imports no stage module<br>(d) **machine**: `stages/machine.py` holds the dict, `route_next`, `exempt`, `route_target` and `advance`, which keeps what every move shares: `require_legal`, the no-owners refusal, the move into `merged`, the comment and label on entering `needs-human` or `approved`, the worktree cleanup on a terminal stage and `record_move`. It imports the stage modules, and they never import it<br>(e) **behaviour**: every route and every move gives the same result and the same refusal text as before<br>(f) **layer test**: `tests/test_lib_layers.py` drops step 5's exception and checks the order inside the package: `shared`, then the stage modules, which never import each other, then `machine`<br>(g) **manifest**: list the new files in `manifest.json` and drop `factory/lib/stages.py` | (a) `grep -rn "def stage_route" factory` prints nothing<br>(b) a test finds, for every stage in `TRANSITIONS`, a module in the dict with callable `route` and `move`<br>(c) `git diff origin/main --stat -- tests` lists only `tests/test_lib_layers.py` and the test in (b)<br>(d) `wc -l factory/lib/stages/*.py` shows no file over 400 lines<br>(e) `bash factory/checks.sh` passes | | todo |
| 8 | route folds into job | (a) **command**: new `job route <job>` does what `factory/bin/route` does today (reads `risk` and `surfaces` from the job's intake, looks them up in `routing` and `surface_reviewers`, skips the `ui` surface without `frontend`, records the agent set, prints it), with the same output line and the same refusals<br>(b) **remove**: delete `factory/bin/route` and the `job agents` command, and drop `route` from `manifest.json`<br>(c) **callers**: `job next` prints `run: factory/bin/job route <id>` for an accepted job with no agents, and `advance`'s refusal names the same command. `.claude/skills/factory/SKILL.md` names `factory/bin/job route` wherever it names `factory/bin/route`<br>(d) **tests**: `tests/test_route.py`, the `route` helper in `tests/harness.py` and the route line in `tests/test_next.py` drive `job route`<br>(e) **docs**: the Next entry in `GLOSSARY.md` names `job route` and no longer `factory/bin/route`. A `CHANGELOG.md` Upgrading line says `factory/bin/route` is now `job route` | (a) `test -e factory/bin/route` fails<br>(b) `grep -rn "bin/route" .claude factory GLOSSARY.md README.md INSTALL.md manifest.json` prints nothing<br>(c) `job agents 1 '{}'` exits non-zero with the usage text<br>(d) a test drives `job route` on a job with intake `risk` and `surfaces` and reads the agent set from `job.json`<br>(e) `bash factory/checks.sh` passes | | todo |
| 9 | Scripts share the lib | (a) **events**: `store` gains `append_event(job_id, event)`, used by `save` and by `gate` for its `checks` events, and `store` gains `read(job_id)`, which reads a `job.json` without the lock and raises on a file it can't parse. `gate` reads `job.json` and `events.jsonl` through `store`. The best-effort rule for a `checks` event that can't be written stays<br>(b) **preflight**: `preflight` imports `MODEL_NAME` and `CONFIG` from `lib.config` and reads the jobs that hold a brain pin with `store.read`. It still skips a `job.json` it can't read, with today's warning<br>(c) **config**: `gate` and `preflight` read `config.json` only through `lib.config`<br>(d) **tests**: the `MODEL_NAME` test in `tests/test_resolve.py` reads the one rule in `factory/lib/config.py`<br>(e) **docstring**: `store`'s docstring says it is the only module that reads and writes `job.json` and `events.jsonl`. The `job` docstring, which `job --help` prints, is not changed | (a) `grep -n -e "read_text" -e "open(" -e "glob(" factory/bin/gate factory/bin/preflight \| grep -e job.json -e events.jsonl` prints nothing<br>(b) `grep -rn "MODEL_NAME = " factory` prints one line<br>(c) `grep -n "config.json\").read_text" factory/bin/gate factory/bin/preflight` prints nothing<br>(d) a test gives `preflight` a truncated `job.json` and gets today's warning and no traceback<br>(e) `job --help` prints the same text as before the step<br>(f) the gate's tests in `tests/test_gate.py` and `tests/test_fix_pass.py` pass unedited<br>(g) `bash factory/checks.sh` passes | | todo |

## Needs the owner

- **Before step 0 is queued:** add `factory/lib/*.py` and `factory/lib/*/*.py` to the Python syntax
  loop in `factory/checks.sh`, skipping a pattern that matches no file. It is a protected path, so
  the builder can't.
- **Before step 0 is queued:** let #138 merge, or hold it until step 9 is merged. Step 0 already
  changes `factory/bin/job` and moves `factory/bin/leakcheck.py`.
- **Step 8:** it changes `.claude/skills/factory/SKILL.md`, which is on `escalate_paths`, so the job
  stops at `needs-human` for the owner's decision.
- **Each step:** run it with no other job that touches `factory/bin/job` in flight, and merge it
  before the next one is queued.

## Docs to update

| Step | Doc | Change |
|---|---|---|
| 0 | `docs/threat-model.md`, `CHANGELOG.md` | The moved files' new paths; an Upgrading line that `software-factory update` adds `factory/lib/`. |
| 8 | `GLOSSARY.md`, `CHANGELOG.md`, `.claude/skills/factory/SKILL.md` | The glossary and the skill name `job route` only; the CHANGELOG says `factory/bin/route` is now `job route`. |
| 9 | `docs/threat-model.md` | `store` is the one reader and writer of the job files, if the model names `gate`'s own writes. |

Each step's spec puts its rows in `## Files`. `GLOSSARY.md` is in `prose_paths`, so its row also
gets a Docs brief heading and the prose-writer writes it; the builder writes the rest. Steps 1 to 7
change nothing a reader of the docs can see, and add no `CHANGELOG.md` line.

## Open

- **The release:** on hold. A target project gets the layout only through `software-factory
  update`, so the owner decides when to tag one after step 9.
- **The large test files:** `tests/test_next.py` (1,046 lines) and `tests/test_prose.py` (807) could
  be split along the same lines as the modules. Left out of this epic.
- **Unit tests for the pure modules:** `conflicts` and `reports` can be tested without a temp repo.
  None are required here.
- **The `_moves` queue and the save order:** the prose-workflow plan's Open section lists three
  faults in how `advance` and `save` log and rename. Step 2 puts that code behind `store`'s
  functions and keeps its behaviour, so the faults stay open, now in one place.
- **`dashboard`:** `factory/dashboard.html` reads each `job.json` in the browser, and
  `factory/bin/dashboard` reads `config.json` again on each request and falls back to a default
  when it can't. Both stay as they are.
