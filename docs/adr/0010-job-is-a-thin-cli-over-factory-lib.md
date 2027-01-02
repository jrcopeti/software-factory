# 10. `job` is a thin CLI over `factory/lib/`

Status: accepted, 2026-12-17

amended_by: [ADR 14](0014-the-dashboard-server-builds-the-board.md), 2026-12-20. `factory/lib/board.py` reads
`job.json` read-only for the dashboard; `store` is still the one module that writes it.

amended_by: issue #580, 2027-01-02. The modules `conflicts` and `syncbase` are removed.

amended_by: issue #558, 2027-01-02. The module `jsonfile` is added.

`factory/bin/job` grew to 2,224 lines in one file and changed in 86 commits in December 2026. It
held the job files, the GitHub and git calls, the routes, the moves, conflict resolution, the brain
pin and the cost count together, and any function could call any other. A change to one stage was
made twice, in `advance` and in `stage_route`. Every job that touched the
file conflicted with every other one, and a reviewer had to read the whole file to trust a diff.

So the code moves into a package, `factory/lib/`, and three rules hold it in shape:

- **`factory/bin/` holds only executables.** Each one puts `factory/` on `sys.path` and imports from
  `lib`. `factory/bin/job` keeps the usage text and the dispatch from a command to its function, and
  nothing else. `factory/bin/dashboard` follows the rule too: it keeps only `main` and imports the
  server code (the HTTP handler, the port choice and the PR state cache) from `lib.dashboard_server`.
- **Imports point one way.** The modules are in one ordered list, and a module imports only from
  modules earlier in it: `config`, `jsonfile`, `checkskey`, `leakcheck`, `reports`, `board`, and `dashboard_server`, then
  `tools`, then `paths` and `store`, then `issue`, `cost`, `brain`, `digest` and `reviews`, then `owners`, `stages`,
  `closeout` and `commands`. `tests/test_repo_lib_layers.py` holds the list and fails on an import that
  points the other way. BRN-14 dropped its 400-line limit, because the limit made a new command need a module made to fit a number. `reviewers` and `round_reviewers` live in
  `reports`, so `board` can pick a round's reviewers without importing `reviews`. `reviews` imports them
  from `reports`, and `stages.shared` and `stages.review` still import them from `lib.reviews`.
- **A stage's route and its move live in one module.** `factory/lib/stages/` has one module per
  stage (`intake`, `spec`, `build`, `prose`, `gate`, `review`, `approve`) and one, `waiting`, for
  `needs-info`, `needs-human` and `approved`. Each has two functions: `route(job)` returns what
  `job next` prints, and `move(job, to)` checks and makes the move. A dict maps a stage to its
  module. What happens on entering any stage (the comment and label for `needs-human` and
  `approved`, the worktree cleanup, the event line) stays once in `advance`. Inside the package the
  order is `shared` (what more than one stage calls), then the stage modules, which never import
  each other, then `machine` (the dict, `advance` and the route functions).

[ADR 9](0009-each-round-runs-only-the-work-it-has.md) stands: `job next` is still the only route,
and `advance` still checks a move before it makes it. This ADR only says where that code lives.

`store` is the one module that writes `job.json` and `events.jsonl`, and it reads them for every
module but `board`. `board` reads each `job.json` itself, read-only, from the folder it is given, and
writes no file. `gate` and `preflight` go through `store` and read `config.json` through `config`.
The exceptions are `dashboard_server` and `board`, which read `config.json` themselves. `board` reads
only its `name` key. Both fall back to a default when the file can't be read or parsed: `lib.config`
stops on a broken file, and the dashboard must still start on one.
`store`, `board` and `dashboard_server` read these files through `read_json` in `jsonfile`, so a bad file is
refused the same way by all three. `lib.config` keeps its own read.

Plain modules and a dict were chosen over a `Stage` base class with a subclass per stage: nothing
varies between stages that a base class would hold, and two functions are less to learn. `gh` and
`git` are not passed in as parameters. The tests run `job` as a subprocess with a fake `gh` on
PATH, and a second way to swap them would be a seam with one adapter.

The cost is more files in the manifest, a `sys.path` line in each script, and a target project
that must run `software-factory update` to get the layout: the update adds `factory/lib/` and
removes the files that moved out of `factory/bin/`.
