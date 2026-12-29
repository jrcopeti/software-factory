# Dashboard: devlog

## 2026-12-20: Dashboard epic planned (steps 1 to 12)

The owner asked for a design review of `factory/dashboard.html`, then for an epic that fixes what the
review found and adds what the page lacks.

Reading the source found these facts:

- The page is 885 lines in one file: about 276 of CSS, 35 of markup and 560 of script.
- Three functions each read a file's first line with rules of their own (`verdictOf`, `tone`, and
  the stage and resolver badges), and file paths are built inline in six places.
- `render()` fetches inside its per-job loop, so jobs load one after another, and every poll
  re-reads the files of finished jobs.
- The script has twelve module-level variables, five of them caches. PR state lives in three. The
  first-line cache is never refreshed for a file that is not open, and `setInterval` starts a poll
  while the last one may still run.
- `tests/test_dashboard.py` matches about 140 strings in the page's source.
- `factory/lib/reports.py` already reads a first line and a review verdict, `round_reviewers` in
  `factory/lib/reviews.py` already picks a round's reviewers, and `sync` already writes the current
  round's gate and review verdicts to `job.json`. Nothing in Python reads a resolver report's first
  line or decides a file's tone.
- `job.json` has `started` and `ended`. `events.jsonl` has one line per move and none for the job's
  creation.
- `factory/lib/cost.py` reads each message's token counts to price them and keeps only the price.
- The Done column holds 136 jobs, 130 merged and 6 rejected.
- The builder agent has no Skill tool, so a factory job can't run a design skill.

The grill decided:

- The prefix is DSB.
- The server builds the board, in a new `factory/lib/board.py`, and the page draws what it gets
  (ADR 14, which amends ADR 7). The browser-side loader module of the first proposal is dropped.
- The page is split into files first, with no change in behaviour.
- The source-text tests are replaced step by step with unit tests of `board.py` and browser tests.
- Archived is a timestamp in `job.json`, not a stage, and only for a merged or rejected job. The
  folder does not move.
- `job archive` and `job unarchive` are `job` commands, with `--all` and `--older-than <days>`.
  Each change is logged in `events.jsonl`. `job summary` is unchanged.
- The dashboard server takes `POST /archive/<job>` and `POST /unarchive/<job>`, with an `Origin`
  check. `/archived-jobs` is the same page in an archive view, a grid of cards.
- Footer totals count the jobs of the view on screen.
- Tokens are four counts in `job.json`, shown as one compact total. There is no backfill.
- One PR status chip: Draft, Open, Mergeable, Conflict, Merged or Closed, the same on the card and
  in the drawer. The `MERGE IT` flag stops changing colour. The board carries the status, refreshed
  in the background, and `GET /pr-state/<n>` goes.
- The drawer shows a job's start and end times.
- The design direction is a step done by hand with the `ui-ux-pro-max` skill. Light mode follows the
  system, with a remembered toggle. The redesign is last.
- Each step runs alone, in order.

One choice was made while writing the plan and was not put to the owner in the grill: a draft PR
that conflicts reads Draft, not Conflict. It is in the plan's Decisions for the owner to confirm or
change in the plan PR.

`GLOSSARY.md` got a Dashboard section: Dashboard, Board, Card, Drawer, Archived job, Archive, PR
status and Tokens.

## 2026-12-20: Review of the plan, four fixes

`/code-review` on the plan found four problems, all in how the server meets `factory/lib/`:

- **The lock.** `store.load` holds a job's lock until its process exits. An archive made inside the
  server would block every later `job` command on that job. The server now runs `job archive` and
  `job unarchive` as subprocesses (steps 7 and 8, ADR 14).
- **The config.** `reviews.py` and `tools.py` read `config.json` on import, so a board that imported
  them would crash in the fixture folder and on a broken config. `board.py` now imports only
  `reports.py`, and `reviewers` and `round_reviewers` move there (step 2).
- **Reading `job.json`.** `store` is bound to `factory/jobs`, so the board reads `job.json` itself,
  read-only. ADR 14 now amends ADR 10 on this point.
- **A check that could not pass.** Step 5's `grep` for `pr-state` over `tests/` hits two plan-epic
  fixtures. It now covers the dashboard's own files, with a test for the 404.

## 2026-12-20: Two open points become steps, 14 steps in all

The owner asked for both of the plan's first two open points to be built, before the plan merged.

- **The handler moves to `factory/lib/`.** New step 2 moves the HTTP handler, the port choice and the
  PR state cache to `factory/lib/dashboard_server.py`. It comes right after the file split, so every
  later step adds server code in its final place.
- **The factory archives old jobs by itself.** New step 9 does it inside `job queue`, which every
  `/factory run` starts with. A background thread in the dashboard server was rejected, because the
  server should not write without the owner's click, and a scheduled task because every target
  project would have to set it up. The key is `dashboard.archive_after_days`: off when missing or
  `0`, and `7` in the template.

The other steps were renumbered: the old 2 to 6 are now 3 to 7, the old 7 is 8, and the old 8 to 12
are 10 to 14. The entries above use the old numbers.

One choice was made while writing the step and not put to the owner: `job unarchive` marks a job as
kept, and the queue never archives a kept job. Without it the next run would archive again a job the
owner had just put back.

## 2026-12-20: Second review of the plan, six fixes

`/code-review` on the 14-step plan found six problems:

- **Auto-archive moved out of `job queue`.** The factory skill also runs `job queue` to answer a
  question and after each finished job, so archiving there would change jobs on a read-only
  question. Step 9 now adds `job archive --auto`, and the skill runs it once at the start of
  `/factory run`. The owner had agreed to "inside `job queue`"; the intent, once per run, is kept.
- **"One field" was no longer true.** An unarchive also sets `kept`. The plan, ADR 14 and the
  threat-model row now say the dashboard changes only whether a finished job is archived.
- **The glossary said only the owner archives.** The Archived job entry now names the factory too.
- **Step 2 left out `die`,** which `bind` and `main` both call.
- **Step 2 moved a second reader of `config.json` into `factory/lib/`.** It is now a stated exception
  to ADR 10, because the dashboard must start on a broken config.
- **A check that could not fail.** `sync-issues.py` turns an escaped pipe in a cell into a plain one,
  which broke step 4's `grep`. It now uses three `-e` patterns.

## 2026-12-20: Step 1 built, the page split into files (#440)

The dashboard's CSS moved byte for byte from `factory/dashboard.html` to
`factory/dashboard/dashboard.css`. Its script moved into five native ES modules beside it:
`load.js`, `board.js`, `drawer.js`, `markdown.js` and `main.js`. The page loads `main.js` with
`<script type="module">`. Only `import` lines and `export` prefixes were added, and no function
body changed. `manifest.json` installs the six files. The source-text tests read the page and the
modules as one string through `source()` in `tests/dashboard_page.py`, and a new test fails when a
dashboard file is missing from the manifest.

One placement differs from the plan. The click and keydown listeners went to `drawer.js`, not
`main.js`. The click listener assigns `openPath` and `openText`, and a module can't assign a binding
it imports, so the listeners stay beside the drawer state they write. `main.js` only reads
`openJobId`.

The fixture board drew the same HTML as before the split, and the dashboard tests and the browser
test passed.

## 2026-12-20: Step 2, the server code moves to factory/lib (#425)

Everything in `factory/bin/dashboard` but `main` moved to a new `factory/lib/dashboard_server.py`:
the constants, `die`, `main_worktree`, `port_for`, `cache_seconds`, `read_cache_seconds`, `PrStates`,
`Handler` and `bind`. Names and bodies are unchanged. The script keeps its docstring and `main`, and
gains the `sys.path` line that `job` and `gate` have.

- **The config.** `read_cache_seconds` still reads `config.json` itself and falls back to 60 seconds.
  The module imports nothing from `lib`, so the server still starts on a missing or broken config. A
  new test in `tests/test_dashboard.py` starts the dashboard on a `config.json` that is not JSON and
  gets the page.
- **Test setups.** `tests/dashboard_page.py` loads the new module, so the existing assertions on
  `port_for`, `main_worktree`, `bind` and `cache_seconds` are unchanged. `DashboardTest` now copies
  `factory/lib/` beside the copied script. The harness already did.
- **Layers and docs.** `dashboard_server` is in `ORDER` right after `reports`, and the file is in
  `manifest.json`. The fixture recipe in `factory/project.md` copies `factory/lib/`. ADR 10 records
  the move and the config exception.
- **Review.** The mutant review found four old gaps that came along with the moved lines. New
  `DashboardTest` tests now pin a known port and port 8999, a refused port in `bind`, the cache time
  read from a valid `config.json`, and the project folder of a factory outside git.

## 2026-12-20: Step 8, the job archive command (#439)

`factory/lib/store.py` gets `set_archived`, which sets `archived` to the current time on a merged or rejected
job, or removes it, and logs an `archive` or `unarchive` line in `events.jsonl`. `save` now takes extra events
and appends them with the queued moves, so `job.json` and the event change together. An unfinished job is
refused and nothing is written. The stage, `ended` and the folder never change.

`factory/lib/commands.py` gets `job archive <job>...`, `job archive --all`, `job archive --older-than <days>`
and `job unarchive <job>...`. Named jobs are all or nothing: every one is checked before any is written, so one
unfinished job refuses the whole run. `--older-than` skips a job with no `ended`, or one that doesn't parse,
and refuses a day count that isn't a whole number, 0 or more. No new lib module was needed.

`tests/test_cmd_archive.py` covers each form, the refusals with `job.json` byte-identical, the skip lines, the
event lines and a `job summary` that prints the same before and after.

Review found that a digits-only day count of 4300 digits or more crashed `int()`. A count of 13 digits or more
now archives nothing, since no date is that old, and a test covers an `ended` that doesn't parse.

## 2026-12-20: Step 8a added, and step 5 amended

Two problems the reviewers found while building steps 1, 2 and 8 become plan work. Neither was caused by
those PRs.

- **Step 8a, a corrupt `job.json` is refused.** `all_jobs()` in `factory/lib/store.py` loads every job
  folder, and `read()` raises on a `job.json` it can't parse. `factory/bin/job` catches only `Refused`, so
  one bad file crashes `job queue`, `job create`, `job summary`, `job archive` and finding a job by issue
  number, each with a traceback. From step 9 on, every `/factory run` starts with `job archive --auto`, so
  the step comes right after 8. `load()` will refuse with a message that names the file, as
  `_has_job_or_refuse` does for a folder it can't search. It doesn't skip the folder, because `job create`
  could then make a second job for the same issue. An empty file, text that isn't JSON and JSON that isn't
  an object all count as corrupt. Saves write `job.tmp` and then replace `job.json`, so only a hand edit or
  a disk fault can leave one corrupt. The dashboard side is already step 4's `problems` line.
- **Step 5 gets one task and one check.** `refreshDrawer` in `factory/dashboard/drawer.js` never checks the
  open job again after its awaits, so switching jobs during a refresh can paint the old job's files and
  document into the new drawer until the next poll. It can also reset `openPath`, so the file clicked in
  the new job is lost. The task makes a stale call return before it changes any drawer state. Step 4's polls that never overlap don't cover it,
  because `openDrawer` and a file click call `refreshDrawer` outside the poll loop. Step 5 rewrites this
  function, so the fix goes there rather than into a separate step that its rewrite would undo. Adding to
  an existing row is an exception to how add-step works, and the owner agreed to it for this PR.

A third finding needs no step: the dashboard tests fail when `GIT_DIR` is set. They did on `origin/main`
too, no hook or CI run sets it, and `tests/test_preflight.py` already sets it where it matters.

## 2026-12-20: Step 8a, a corrupt job.json is refused (#445)

`load()` in `factory/lib/store.py` now refuses a `job.json` it can't read or parse, or that isn't a JSON
object. The message names `factory/jobs/<id>/job.json` and tells the owner to repair the file or move the
folder out of `factory/jobs/`. `factory/bin/job` already catches `Refused`, so `job queue`, `job summary`,
`job archive`, `job create` and finding a job by issue number print one line and exit 1, not a traceback.
`all_jobs()` still refuses and doesn't skip the folder, so `job create` can't make a second job for the
same issue. A folder with no `job.json` is still ignored.

`read()` was left raising as before, because `preflight` and `gate` rely on its exceptions.

The tests are in `tests/test_cmd_corrupt_job.py`, not the plan's `tests/test_store_corrupt_job.py`.
ADR 12's prefix check fails on `test_store_`. They cover a lone `{`, an empty file, text that isn't JSON and
a JSON list, and check that the good job's `job.json` is byte-identical afterwards.

## 2026-12-21: Step 8b added, a malformed job.json is refused

The adversarial reviewer on #445 found that a `job.json` holding `{}` still crashes `job summary` with a
`KeyError` traceback that shows the absolute repo path. `main` did the same before 8a, and 8a covered only
files that aren't a JSON object. Step 8b follows on from 8a in the same function.

- **Keys checked:** `id`, `issue`, `title`, `stage`, `round` and `worktree`, plus `pr`, `cost_usd`,
  `started` and `ended`. The round settled on the first six. The plan review then showed that `job queue`
  reads `pr`, and `job summary` reads `pr`, `cost_usd`, `started` and `ended`, all without a default, so a
  file with only the six would still end in a traceback. The list is now the keys the three listing
  commands read, all written by `job create` since the first job. `pr` and `ended` may be null, as
  `job create` writes them. Keys added later (`owners`, `prose`, `fix`, `brain`) are not checked,
  because older job folders lack them.
- **Types:** the text keys must be strings, `issue` and `round` whole numbers and `cost_usd` a number,
  with `true` and `false` refused. The value of `stage` is not checked, so `store` stays free of the stage list.
- **Id matches the folder:** a hand-copied folder with another job's `id` would make `save()` write into
  the wrong folder, so it is refused too.
- **Message:** 8a's shape: the file, every bad key in order, and the same "repair it or move" text.
- **Done when** includes that every fixture job under `tests/` still loads, the guard against a key
  list that is too strict.

## 2026-12-20: Step 3, the board model in Python (#426)

A new `factory/lib/board.py` has `board(jobs_dir)`, which works out every card from the job folders the
way `board.js`, `load.js` and `main.js` do today. Nothing calls it yet, and the page doesn't change.
Step 4 serves it.

- **The shape.** The result has `repo`, `problems`, `columns` and `jobs`. Each of the seven columns has
  its label, who, cls, stages and its job ids newest first. Each job has its `job.json` fields, its
  column, `live`, `owner`, `flag`, `risk`, `cost`, the brain line and paths, the builder and prose
  badges, one entry per round with the gate and each drawn reviewer's verdict, and one entry per
  resolver attempt. A job with an unknown stage adds a `problems` line and keeps its entry with no
  column, so totals still count it. A missing `cost_usd` is 0.0.
- **Reuse and no config.** `board.py` imports only `reports` from `lib`. `reviewers` and
  `round_reviewers` moved there from `reviews.py` unchanged, and `reviews.py` imports them. `board.py`
  reads each `job.json` itself, read-only, and the `name` of `config.json` with a silent fallback to
  the first `issue_url`.
- **One difference from the page.** Review verdicts are read with `reports.verdict`, as the review
  stage reads them, so a review file that says `VERDICT: FAIL` or `GATE: PASS` is `invalid` here,
  where the page shows it as a verdict. The gate line keeps the page's rule.
- **Layers and tests.** `board` is in `ORDER` right after `reports`, and the file is in
  `manifest.json`. New `tests/test_dashboard_board.py` runs `board()` on the fixture jobs and on small
  jobs in a temp folder, and imports it in a subprocess from a copy of `factory/lib/` with no config.
- **Review.** The adversarial review showed that one agent file that isn't valid UTF-8 made the whole
  `board()` call raise, and so did a deeply nested `config.json`. Now an unreadable review or
  `checks.md` reads as `invalid`, an unreadable badge or resolver file as an empty line, and the
  config read also catches `RecursionError`. The mutant review found six untested rules, and each now
  has a test: earlier rounds in a picked stage, the Owner and Done stages, the live stages, only the
  last resolver running, a `name` that isn't a string, and a brain with no files.
- **Second review round.** A badge, resolver or gate file whose first line is fine and whose bad
  bytes come later now reads its first line, with the bad bytes replaced as the page's decoder does.
  Before, one bad byte made the whole file read as empty. A review file like that still reads as
  `invalid`, because the factory's own verdict reader can't read it. New tests put a folder where a
  `checks.md`, badge or resolver file belongs.

## 2026-12-21: Step 4, the board comes from the server (#427)

The dashboard server answers `GET /board.json` with `board()` for its `jobs/` folder, and the page
draws it with one request per poll (PR #455).

- **The route.** `factory/lib/dashboard_server.py` imports `board` and answers `GET /board.json` the
  way it answers `/pr-state/<n>`: 200, `application/json` and a `Content-Length`. `HEAD /board.json`
  gets the same headers with no body. It reads no config key, so the server still answers with a
  missing or broken `config.json`.
- **Bad job folders.** `board()` used to raise on one bad `job.json`. Now it lists every job folder
  and reads `job.json` inside a guard. A folder with no `job.json` is still skipped. A file that can't
  be read (a folder with mode `000`, say), isn't valid JSON or UTF-8 (deep nesting too), or whose top
  level isn't an object gives one `problems` line that names the folder and the reason, and no entry.
  The other jobs are still returned.
- **The page.** `main.js` fetches `board.json` and keeps the board's `jobs` for the drawer. It sets
  the repo line from the board's `repo`. `board.js` draws columns, cards, round rows, badges,
  resolver rows, the brain line, the banner and the totals from the board alone. The loader, the
  round verdicts and their cache, the resolver lines, the column table, the live stages and the
  verdict rules are gone from `load.js` and `board.js`. PR state still comes from `/pr-state/<n>`,
  and the drawer still lists files from the directory listing. Its header now reads `cost` and the
  length of `rounds`. On the fixture jobs, the board's HTML is the same as before.
- **Problems turn the bar red.** With a broken `job.json` the poll no longer fails, so a non-empty
  `problems` now puts the status bar in its error state with the problem lines. The banner still
  lists them, and every good card still draws. This also applies to a job with an unknown stage.
- **Polling.** `setInterval` is gone. Each poll schedules the next one 2000 ms after it ends, success
  or failure, so two polls never overlap.
- **Tests.** `tests/test_dashboard.py` lost the pins on rules that moved to Python: the brain line,
  the build column and live stages, the builder, prose and resolver badge rules and the fetches of
  their files. It gained a check that `main.js` has no `setInterval`. New server tests cover the
  fixture jobs, a broken `job.json` beside a good job, a `config.json` that isn't JSON and `HEAD`. New
  board tests cover invalid JSON, a JSON array and a mode-`000` folder. The browser test is
  unchanged and passes.
- **Measurement.** On the owner's laptop, `board()` took 2.3 ms for the 11 fixture jobs and 98 ms for
  200 generated jobs, each with one round, its gate and seven review files. That is about 5% of a
  2-second poll, so no cache is needed yet.
- **Review.** The adversarial review showed that a `job.json` holding `NaN`, `Infinity` or a number
  beyond a float's range (`1e999`) put a bare `NaN` or `Infinity` into `board.json`, which the page's
  `JSON.parse` rejects, so the whole board failed. `board()` now refuses those numbers as a not-valid-JSON
  problem line. A second folder whose `id` an earlier folder already has is now a problem line too:
  the columns carry ids, so it drew one job twice and hid the other. A `job.json` saved with a UTF-8
  BOM is read, as the old page read it. The mutant review asked for tests that a folder with no
  `job.json` and a plain file in `jobs/` give no problem line, and for a new browser test that checks
  the builder and prose badge colours and the totals line. Timed again on a heavily loaded machine,
  `board()` took the same time on this branch as on main for the 200 jobs, so the guard adds no
  measurable cost.
- **Owner feedback.** A `job.json` that parsed but had a wrongly typed field (a string `round`, a
  non-numeric `cost_usd`) still made the request fail with no answer, and a huge `round` hung the
  server in the rounds loop. A failure while building one card is now a problem line for that folder
  and no card, a `round` above 100 is refused the same way, and a non-string `issue_url` no longer
  breaks the repo line. The board browser test now runs `agent-browser` with the cleaned git env.
- **Round-4 review.** A string `cost_usd` such as `"NaN"` or `"1e999"` passed `float()` and put `NaN`
  into `board.json` again. `card()` now refuses a cost that isn't finite, so it is a problem line, and
  a test pins the round cap at 100.

## 2026-12-21: Step 5, the drawer comes from the server (#428)

The dashboard server answers `GET /job/<id>.json` with a job's card and file list, and the drawer
draws from it on every refresh (PR #459).

- **The model.** `factory/lib/board.py` gets `job_files(jobs_dir, job_id)`. It lists every `.md` file
  under the job folder, without following symlinked folders, each with its path, its group and the
  tone of its first line. The file order (`fileRank` in `drawer.js`) and the tone rules (`tone()` in
  `markdown.js`) moved here unchanged. The card is the one `board()` builds, or `null` when the
  folder's `job.json` is missing or the board can't use it. The guarded `job.json` read is now one
  helper, `read_job`, that `board()` and `job_files()` both call, and `board()`'s output is unchanged.
- **The route.** `factory/lib/dashboard_server.py` answers `GET /job/<id>.json` with `job_files()`. It
  percent-decodes the id and compares it with the names of the folders in `jobs/`, so it never builds
  a path from it. An id that is no folder name, such as `..%2f..%2fconfig.json`, an unknown id or a
  plain file, gets 404, and so does any other path under `/job/`. The route reads no config key.
- **The page.** The drawer fetches `job/<id>.json` on every poll, on open and on a file click, so a
  closed file's dot follows its first line. The directory-listing reader (`listFiles` and its
  `DOMParser`), the first-line cache, `fileRank`, `sortFiles` and the JS `tone()` are gone. `load.js`
  stays for `fetchText`, `prState` and the tour readers. The header comes from the endpoint's card.
- **Times.** A new `d-times` line under the job number shows `Started <local time>`, and
  ` · Ended <local time>` once the job has ended.
- **Race.** `refreshDrawer` notes the open job and file when it starts and returns after any await
  once either changed, before it sets `openPath` or `openText` or draws anything.
- **Banner.** `markdown(src, tone)` draws the verdict banner from the tone the server gave the open
  file. Its Summary box and blockquotes pass no tone.
- **Tests.** New `job_files` unit tests cover the order, the groups, every tone, symlinks, the ids
  that get `None` and a broken `job.json`. New server tests cover the route's 200, its 404s and a
  `config.json` that isn't JSON. The new `tests/test_dashboard_browser_drawer.py` checks a dot that
  changes, the times, a held fetch from an earlier job and the banner. The three text pins on the
  moved order and tone rules are deleted, and so are the two pins on the JS round order, which
  `test_dashboard.py` read from the page source.
- **Round-1 review.** The adversarial review showed that a first line rewritten between the
  endpoint fetch and the text fetch left a green banner on a `VERDICT: CHANGES` file, so the drawer
  now redraws the document when the open file's tone changes too. A job folder that disappears while
  its drawer is open put a 404 in the status bar on every poll. The drawer now returns quietly on a
  404, as it did when a job left the board. The mutant review asked for tests of a held file-text
  fetch from an earlier job, a job with no card, a percent-encoded id and a round's last reviewer
  before the next round. The UI review moved the header's number lines clear of the close button at
  phone width.
- **Round-2 review.** The quiet 404 also fired when a card was first opened, so a card with no
  matching job folder showed the previous job's files and text under it. Opening a card now draws
  that card's header from the board and clears the files and the document. A 404 is quiet only for
  a job the drawer has already drawn, and otherwise shows its error. The mutant review asked for a
  test that a second file with the same tone, or a longer body, redraws the document, and that an
  unchanged file is not redrawn on every poll.
- **Round-3 review.** The mutant review showed that no test sent a late 404 from an earlier job,
  so the guard after the endpoint fetch could go without a failing test. A new browser test holds
  that 404 while another job opens and checks the drawer and the status bar stay clean. The
  `factory/bin/dashboard` docstring now describes `GET /job/<id>.json`, not the directory listing.
- **Round-4 review.** The adversarial review showed that a 404 on an earlier job's file text, let
  through after another job opened, put that error under the open job and left it there. A fetch
  that fails once the drawer has moved on is now dropped, for the job endpoint and the file text.
  New browser tests cover a late 404 on the file text, a failed endpoint fetch from an earlier job,
  and the open job's own failed file text, which still shows its error.
- **Round-5 review.** The mutant review asked for two more tests, and the code is unchanged: the
  open job's own failed endpoint fetch shows the request's error, and a late failure on the file
  the reader left, in the same job, keeps the status bar clean.

## 2026-12-21: Step 5a added, the drawer drops stale answers in one place

Step 5 (#428, PR #459) took six review rounds. From round 2 on, every finding was the same race in
`refreshDrawer`: a late answer from the `job/<id>.json` fetch or the file-text fetch landing after the
reader had switched job or file. Each round guarded one more await, and the next review found the next
path: a stale tone that kept a green banner on a CHANGES review, a first-open 404 that kept the earlier
job on screen, a late file-text error that overwrote the open job's document, and guards no test
covered. Step 5a replaces those guards with one design.

- **Generation number, not AbortController:** each refresh takes `++generation`, and one check drops
  anything older. That is one integer and one check, with no `AbortError` to keep out of the status bar.
  The fetches are cheap localhost calls, so cancelling them gains nothing.
- **One error path:** card open, file click and poll send their errors to one handler. The file click
  had no catch, so a failed click left the old file shown with no note; it now shows the note as a
  failed card open does.
- **Behaviour kept:** the step changes no behaviour the step 5 reviews settled, and those tests stay.
- **Tests:** one table-driven browser test of 9 rows replaces the per-case late-fetch tests it
  overlaps, and every row must fail when the generation check is removed. A file switch in the same
  job is tested on the file-text fetch only. Both refreshes fetch the same `job/<id>.json`, so the
  HOLD and FAIL helpers would catch the current fetch too, and a late 404 there is already dropped by
  the already-drawn 404 rule, so removing the check would not fail it.
- **Out:** `findTour` and `prState` (step 6 removes `prState`), the 404 a card with no job folder shows
  on every poll (main does the same), and the note's wording.
- **Order:** 5a starts only once step 5 (#459) is merged, since the code it reworks exists only on
  that branch, and its issue is filed after that merge. It is built before step 6, because both edit
  `drawer.js`. `drawer.js` and the tests are not
  escalate paths, so the step needs nothing from the owner.

## 2026-12-21: Step 5a, the drawer drops stale answers in one place (#462)

- **Generation:** `drawer.js` has one module-level `generation`. Each `refreshDrawer` takes
  `++generation`, and one `current()` check after each of its three awaits returns before the refresh
  touches any drawer state or the page. The `stale()` returns and the `.catch(late)` guards are gone.
- **One error handler:** a `try`/`catch` in `refreshDrawer` takes every error of the current refresh,
  from a card open, a file click or a poll, and drops an older refresh's. It writes the note to the
  document and resets `openText`, so the next good answer redraws the file even when its text has not
  changed. `openDrawer` lost its `try`, and `refreshDrawer` no longer rejects.
- **Close:** `closeDrawer` bumps the generation too, so a refresh still running when the drawer closes
  draws nothing, as `stale()` did.
- **File click:** a failed file click now shows its note in the document, where before it left the
  old file on screen with no note.
- **Status bar:** drawer errors no longer reach the status bar. An open job's own failed poll shows in
  the document only.
- **Tests:** one table of 9 rows, {late 200, late 404, late failure} × {switch job on the endpoint
  fetch, switch job on the file-text fetch, switch file in the same job}, generated as one test per
  row. It replaces `late_fetch` and its two tests, the two late-404 tests, the failed earlier-job
  fetch test and the late same-job failure test. Each row records every state the drawer shows after
  the release, so a late draw that the next poll redraws still fails it. Two new tests cover the
  error path: a failed file click shows its note and keeps the status bar clean, and the next good
  poll redraws the open file after its fetch failed.
- **Hand check:** with `current()` forced to `true`, all 9 rows failed: the late 200s drew the earlier
  job's header or file, and the late 404s and failures drew their note over the current file.
- **Round-1 review:** a file click now marks the clicked file `on` at once, so a failed click's note
  sits under the file that failed, not the one shown before. New tests close the drawer while its
  job fetch is held and check that the late answer or failure draws nothing. The plan row cites the
  PR, #463.
- **Round-2 review:** marking the clicked file at once moved the highlight off the shown text when a
  drawn job's folder had gone, because that refresh returns quietly. The handler now moves the
  highlight to the open file only when it writes a note, and a test pins the removed-folder click.

## 2026-12-21: Step 6, one PR status (#429)

- **Status function:** `board.py` gets `pr_status`, which turns a `gh pr view --json state,mergeable,isDraft`
  answer into `Draft`, `Open`, `Mergeable`, `Conflict`, `Merged`, `Closed` or none. An open draft reads `Draft`
  even when it conflicts. `pr_numbers` lists the PRs of jobs outside Done whose `pr` is a positive int, and
  `board` and `job_files` take the answers and put `pr_status` on each card.
- **Refresh thread:** `PrRefresh` in `dashboard_server.py` replaces `PrStates`. One daemon thread asks `gh` for
  each open PR at start, then every `dashboard.pr_state_cache_seconds`, and keeps the last answer per PR behind a
  lock. A failed call clears that PR's status until the next pass. Requests read a copy and never run `gh`.
- **Removed:** `GET /pr-state/<n>`, the page's `prState` fetch and its caches, `mergeTone`, `mergeWord`,
  `approvedFlag`, `fillMergeStates`, the drawer's own chip cache, and the `.flag.neutral` and `.merge-*` styles.
- **Page:** `links(job)` appends one chip from `prStatusChip`, green for `Mergeable`, red for `Conflict`, plain
  for the rest, so the card and the drawer show the same word. `MERGE IT` keeps one colour, and the Owner hint
  reads `Review PR #<n> on GitHub`.
- **Tests:** unit tests for the seven answers, the draft order, `pr_numbers` and the board's `pr_status`. Server
  tests on the fake `gh` cover the 404 for `/pr-state/7`, a `Conflict` in both endpoints, one call for a failing
  PR, a `board.json` that answers while `gh` sleeps, and no call for a merged job. A browser test sees `Conflict`
  on the `008-approved` card and in its drawer. `DashboardMergeStateTest` is gone.
- **Fake `gh` sleep:** the fake `gh` takes a `pr_view_sleep` fixture key, so a test can hold a `pr view` call
  without a new script.
- **Round-1 review:** a `job.json` whose stage is a list or an object no longer stops every refresh pass, and an
  odd `mergeable` from `gh` reads `Open` instead of dropping the card. `bind` now requires the refresh object. New
  tests start `PrRefresh` with a short interval and check that a later pass shows a new status, that a failed `gh`
  clears the last good one, and that a pass that raises leaves the thread running. The browser test also checks
  the green `Mergeable` chip.
- **Round-2 review:** `PrRefresh` gets `stop()`, which ends the thread after its pass, and `PrRefreshTest` stops
  each thread before it restores the environment, so a test thread never runs the real `gh`. `DONE` now comes from
  the Done column, and `board` and `pr_numbers` share `job_folders`.
- **Round-3 review:** `stop()` takes a `timeout` (one `gh` call plus a second by default), joins only a started
  thread and returns whether the thread ended. Two tests cover it: a `stop()` during a slow `gh` pass ends the
  thread, and a `stop()` on a refresh that never started returns True. The list or object stage test now pins
  `pr_numbers` to `[1, 2, 3]`, and ADR 7 gets an amendment line saying `GET /pr-state/<n>` is gone.

## 2026-12-22: Step 6a added, a transcript that starts with an attachment

On 2026-12-22 every `job next` stopped with `KeyError: 'message'` in `prompt_text` in
`factory/lib/cost.py`. No PR caused it: the code is unchanged since 2026-12-20. Claude Code 2.1.352 now
writes attachment lines (the queued command, the environment, the model, the auto-mode rules) before a
subagent's prompt, while every earlier transcript in this project started with it. `cost_usd` read line
one as the prompt, so it crashed on the first new transcript, and `sync` runs it in every `job next`.
That stopped jobs 153 (step 7) and 154 (MUT-7b) after intake. Step 6a fixes the reader before step 7
adds token counts to the same loop.

- **Every user line before the first reply, not a caught error:** a transcript belongs to a job when
  any user line before the first assistant line names its folder. Only catching the `KeyError` would
  stop the crash, but the new transcripts would then never match and every new job would cost $0. Taking
  only the first user line is not enough either: the new transcripts also carry `isMeta` user lines
  (system reminders), and one can come before the prompt.
- **Bad lines are skipped everywhere:** a line that is not JSON, a user line whose `content` is neither
  a string nor a list, or an assistant line with no `id` or `model` is passed over in the prompt search
  and in the usage loop, so one odd or truncated line cannot stop every job again.
- **Tests:** in `tests/test_cmd_summary.py`, one test each for an attachment-first transcript, an
  `isMeta` line before the prompt, no user line, and bad lines. The first-line-prompt tests stay.
- **By hand:** the factory cannot build 6a. `cost_usd` reads every transcript in the project for every
  job, and 6a's own intake agent would write another attachment-first one, so its `job next` would crash
  like 153's. It is built in the owner's session, like step 12, and its issue is filed with
  `--no-factory 6a`.
- **Out:** token counts (step 7), a backfill, and any change to `job summary` output.
- **Order:** 6a is merged before step 7, whose job waits after intake. Step 7's spec is written against
  the fixed reader, and its row is unchanged.

## 2026-12-22: Step 6a, a transcript that starts with an attachment (#467)

- **Reader:** `cost.py` splits the work into `entries` (the JSON objects of a file, one per line), `prompt_text`
  (a user line's text, or None), `reply_usage` (an assistant line's id, model and usage, or None) and
  `job_usage` (one transcript's replies, or none when its prompt does not name the job).
  `cost_usd` keeps its price sum.
- **Skipped, never raised:** a line that is not a JSON object, a user line with no string or list `content`, an
  assistant line with no string `id` or `model`, a usage whose token counts are not whole numbers, a file that
  can't be opened, and bytes that are not UTF-8 (read as replacement characters).
- **Tests:** `test_cmd_summary.py` gets a shared `TranscriptEnv` base and `SummaryTranscriptShapeTest`: an
  attachment first, an `isMeta` line first, no user line, the folder named only after the first reply, bad
  lines between good replies, and a file that is not UTF-8. Five of them fail on the old reader.
- **Check:** `job next 153-DSB-7-tokens-next-to` prints `stage: intake`, and `job summary` gives job 153 its
  intake cost of $0.28, read from an attachment-first transcript.
- **Round-1 review:** the prompt is now the first user line that is not `isMeta` and has text, not any user line
  before the first reply, and the PLAN row says so. An `isMeta` reminder can quote other text, such as the
  coordinator's words naming another job's folder, which tied that transcript to the wrong job. Stopping at the
  prompt also ends the read of a transcript that is not the job's at its first lines: reading every line up to
  the first reply took a bare `job summary` 115 s on the 2236 transcripts here, and now it takes 25 s. In the
  2052 transcripts that name a job, no `isMeta` line names one the prompt doesn't, and jobs 153 and 154 cost
  the same under both rules. A null token count reads as 0, so its reply still counts. A negative count, one
  above `MAX_TOKENS`, more hour writes than cache writes and a line nested too deep for `json` are skipped.
  `reply_usage` returns clean counts, so the price sum reads no raw usage.
- **Round-2 review:** a user line with no text, such as one holding only an image, is no longer taken as the
  prompt, so the scan goes on to the next one. In 105 transcripts here the prompt itself is `isMeta`: skill-run
  agents, whose user lines before the first reply are all `isMeta`. So when no user line without `isMeta` has
  text, the first `isMeta` one is the prompt, and such an agent keeps its cost. The PLAN row's Summary and
  Task 1 now give this rule. A prompt that names two jobs' folders still counts toward both, as on `main`.
- **Round-3 review:** the `isMeta` fallback passes over `<system-reminder>` lines, so a reminder that quotes
  another job's folder can't take a skill-run agent's cost. In the transcripts here, that fallback's reminders
  all start that way and come after the prompt. An assistant line that `reply_usage` skips no longer ends the
  search for the prompt, so it is skipped there as well. The `cost_usd` docstring now says a factory prompt
  names its folder: the real prompts read `Job: <id>. Job folder: …`, so none starts with it.
- **Round-4 review:** `prompt_text` drops `<system-reminder>` blocks before it decides whether a line has text.
  So a user line that holds only a reminder is never the prompt, with `isMeta` or without it, and a prompt that
  follows a reminder in the same line still counts. A reminder with no closing tag runs to the end of its text. This replaces the round-3 test of how the line starts.
  `cost_usd` passes over a path that is not a regular file, because opening a named pipe would block `job next`.
  The PLAN row's Task 2 now names the odd token counts that are skipped.
- **Round-5 review:** a reminder's closing tag can carry an id, as in `</system-reminder id="…">`, which
  Claude Code writes in its request lines. `REMINDER` now reads such a tag as the close, where before it
  read the block as unclosed and dropped the prompt after it. Task 2 also names the skip for more hour
  writes than cache writes. The prompt is still the first user line with text: a user line without `isMeta`
  that came before the real prompt would end the search, but no transcript here has one.
- **Round-6 review:** `drop_reminders` replaces the `REMINDER` regex. It removes closed blocks in one pass
  of `str.find`, where the regex took quadratic time on a line with many closing tags that never end in
  `>`: 17 s for 860 KB. An opening tag with no close is now kept as text, so a prompt that mentions the tag
  keeps its folder. When a transcript has no user line without `isMeta`, any `isMeta` line before the first
  reply can name the job, so a caveat line ahead of a skill-run prompt no longer hides it. A `>` inside a
  tag's attribute still ends the tag: every real id is hex.
- **Round-7 review:** in `drop_reminders` each closing tag now closes the last opening tag before it, so a
  prompt that mentions the tag ahead of a real reminder keeps the words between them, its folder included.
  A tag counts only when its name ends at `>` or a space, so `<system-reminders>` is text, and in list
  content each text block loses its own reminders. It stays linear: 7 MB of tags takes under 0.1 s. A
  reminder that quotes a closing tag still ends there, and no factory prompt does that.
- **Round-8 review:** a closing tag counts only when its own `>` comes before the next `<`, and the tag name is
  checked before that search. Before, each look-alike `</system-reminders` searched ahead for a `>`, which took
  36 s for a 7.6 MB line, and a closing tag with no `>` of its own took a later one, swallowing the prompt's
  folder. Nested reminders stay out: an inner close pairs with the inner opening tag, so the outer block's
  words are kept. Pairing outer blocks instead would drop a prompt's words after a mention of the tag, and no
  transcript here nests them.
- **Round-9 review:** the check that a path is a regular file moved inside `job_usage`'s `try`, because on
  Python 3.10 to 3.12 `Path.is_file` raises when the folder denies a stat. The code review's three points this
  round are the trade-offs already written above: nested reminders, any `isMeta` line in the fallback, and
  the first user line as the prompt.

## 2026-12-22: Step 7, tokens next to cost (#430)

- **Counts:** `cost.py`'s `cost_usd` becomes `cost_and_tokens`, which returns the cost and four token counts from
  the same loop: `input`, `output`, `cache_write` (the 5-minute and the hour writes together) and `cache_read`.
  They come from the replies the cost already prices, each message id once. `sync` writes them to `job.json` as
  `tokens`, four zeros for a job with no transcript.
- **Board:** each card carries `tokens`, `None` for a job without them, and `board.json` carries their sum as a
  top-level `tokens` int. A value that is not four whole counts of 0 or more is a problem line with no card, the
  way a bad `cost_usd` is.
- **Page:** the card adds one span after the cost, `870 tok`, `12.3k tok` or `1.2M tok`, with the four counts in
  its title. The footer ends with the board's total. A job without `tokens` shows no figure.
- **Tests:** `TranscriptEnv` moves to `tests/transcript_env.py`. A new `tests/test_cmd_sync.py` runs `job sync` on
  a transcript with a repeated message id and an hour write, and pins both the counts and the cost. Board tests
  cover the sum and a table of bad values, and a browser test reads `1.2M tok` and its title on the `010-merged`
  fixture and the footer's total.
- **Round-1 review:** each count must now be at most 2^53 - 1, the largest whole number the page reads exactly,
  so a hand-edited `job.json` can't add up to a total that `board.json` would carry as a number the page reads as
  Infinity. New tests cover that cap, `{}`, `0`, `""` and `false` as bad values, and the figure at 0, 999, 1,000,
  999,949 and 999,950 tokens.

## 2026-12-22: Step 9, the factory archives old jobs by itself (#474)

- **Command:** `job archive --auto` reads `dashboard.archive_after_days`. With the key missing or `0` it changes
  nothing and prints nothing. With a whole number above 0 it archives the merged and rejected jobs that ended more
  than that many days ago, through `set_archived`, and prints only the count line. Any other value is refused with
  the preflight fix. It shares the stage, `archived` and days filter with `--all` and `--older-than`.
- **Kept:** `job unarchive` sets `kept: true` in the same save that removes `archived`, and every archive removes
  it. `--auto` skips a kept job, so a job the owner brings back stays on the board.
- **Preflight:** a new check after `pr_state_cache_seconds` fails on a value that isn't a whole number from 0 up.
- **Skill:** `/factory run` starts with `job archive --auto`, once, before its first `job queue`, and stops on a
  failure. `/factory run <n>`, resuming and `/factory <anything>` don't run it. `job queue` is unchanged.
- **Tests:** `tests/test_cmd_archive.py` covers the missing key, `0`, the 7-day limit, rejected, kept, unfinished,
  the unarchive round trip, `kept` cleared by the other archives, and bad values. `tests/test_cmd_queue.py` shows
  `job queue` archives nothing, `tests/test_preflight.py` covers the new check and `tests/test_skill_factory.py`
  the new step.
- **Needs the owner:** `templates/config.json` ships `7`, but `factory/config.json` is protected, so the owner adds
  `archive_after_days` to its `dashboard` block to turn auto-archive on in this repo.

## 2026-12-22: Step 8b, a malformed job.json is refused (#473)

`load()` in `factory/lib/store.py` now also checks a `job.json` that is a JSON object. It refuses one that
lacks any of `id`, `issue`, `title`, `stage`, `round`, `worktree`, `pr`, `cost_usd`, `started` or `ended`,
or has one of the wrong type, or whose `id` is not its folder name. `true` and `false` count as the wrong
type for every key. The keys and their types sit in one small table above `load()`, checked with plain
`isinstance`. Later keys, extra keys and the value of `stage` are not checked.

The message follows 8a: `factory/jobs/<id>/job.json has bad keys (...): repair it or move ...`, with each bad
key in the table's order and `missing`, `wrong type` or `not the folder name` after it. It shows no values
and no absolute path. `read()` and the dashboard's `board.py` are unchanged.

The new tests in `tests/test_cmd_corrupt_job.py` cover `{}` under `job queue`, `job summary` and
`job archive --all`, each naming all ten keys in order, a text `round`, an `issue` of `true`, a `cost_usd`
of `false`, a job without `pr`, an `id` naming another folder, and a job with null `pr` and `ended` and an
extra key that still loads. Each refusal test fails on `main`.

- **Round-1 review:** the tests now check the word after each key (`pr missing`, `round wrong type`,
  `id not the folder name`), not only its name, and a new test shows that a whole-number `cost_usd` still
  loads.

## 2026-12-22: Step 10, the server serves the archive (#477)

- **Views:** `board()` takes `archive=False`. The board view leaves out every job whose `job.json` has
  `archived`; `archive=True` lists only those, newest `ended` first, a missing or non-string `ended` last and
  ties by id, with the Done column in the same order. Both views carry `archived`, the count of archived jobs
  with a card, and their `tokens` count only the listed jobs. `problems` and `repo` are the same in both.
  `/board.json?view=archive` gives the archive view, any other `view` gets 400, and `/archived-jobs` serves
  `dashboard.html`.
- **Writes:** `POST /archive/<job>` and `POST /unarchive/<job>` run `factory/bin/job archive` or `unarchive` with
  `subprocess.run`, an argument list and a 30-second `JOB_TIMEOUT`. Exit 0 answers 200 with `id`, `archived`
  and `kept` read back from `job.json`; a `job: ` refusal answers 409 with its message; a timeout, an `OSError`
  or any other exit answers 500. The server never calls `set_archived` and imports no config-reading module.
- **Id match:** the percent-decoded id must equal a folder name in `jobs/`, found through the new
  `board.job_folder`, which `job_files` now uses too. An id `job` would read as an issue number, a step name or
  an option gets 404 and runs nothing.
- **Origin:** every `POST` whose `Origin` is not exactly `http://127.0.0.1:<port>`, sent once, gets 403 before
  the path is looked at. `GET` and `HEAD` of the write paths still fall to the static 404.
- **Tests:** `tests/test_dashboard_board.py` covers both views, the order, the totals and the count.
  `tests/test_dashboard_server.py` covers each status, the four origins and others, unknown paths, folders
  named `12`, `DSB-10` and `-x`, a `GET` that changes nothing, and `job unarchive` run while the server runs.
- **Recipe:** the Dashboard fixtures recipe in `factory/project.md` also copies `bin/job` and `config.json`,
  so an archive request works on the fixture board.

## 2026-12-22: Step 11, archive and unarchive on the page (#482)

- **Button:** each card in the Done column has an icon button named `Archive <job id>`. A click, or Enter or
  Space on it, POSTs `archive/<id>` to the dashboard server. On a 2xx answer the page sends nothing more, and
  the card leaves the board when the next poll draws `board.json`.
- **View switch:** the page reads `location.pathname`. At `/archived-jobs` it polls `board.json?view=archive`
  and draws one Archived section, a wrapping grid of the same cards, each with its end date and an
  `Unarchive <job id>` button. The header link reads `Archive (<n>)` on the board and `Board` in the archive.
  The footer totals count the drawn view's jobs.
- **Status line:** a failed request shows the server's `error`, or `HTTP <status>`, or the network error,
  escaped, on the status line. It stays through later polls until the next archive or unarchive request.
- **No drawer:** the drawer's click and keydown listeners ignore a button inside a card. A click elsewhere on
  the card, and Enter or Space on the card, still open the drawer in both views.
- **Layout:** the archive grid uses `auto-fill` tracks of at most 360px, so it shows one card per row at a
  360px window with no sideways scroll, and several at 1280px. The board's layout is unchanged.
- **Tests:** the new `tests/test_dashboard_browser_archive.py` covers the round trip, the buttons on Done
  cards only, the footer drop of $5.00, Enter and Space, the no-drawer rule, a 409 whose message holds HTML,
  the header link, the end date and the drawer in the archive, and the 360px and 1280px layouts.
- **Review round 1:** a new request now clears the last error from the status line as soon as it starts,
  showing `<archive|unarchive> <id>…` until its answer or the next poll. On a phone the header's link, repo
  and status wrap as whole items. New tests cover the clearing, the `HTTP <status>` and network-error
  messages, no end date on board cards or for a job without `ended`, and the archive's newest-first order.

## 2026-12-22: Step 12, design direction (#484)

Done by hand in the owner's session with the `ui-ux-pro-max` skill, while step 11 was still in the
factory. The owner picked the look over four rounds of options, each a throwaway page with dark and
light side by side.

- **Rounds:** three directions from the skill (graphite, slate, ledger), then three layouts built from
  two reference designs the owner supplied, then three chip styles, then two passes on the gradients.
- **Agreed:** charcoal in dark and warm stone in light, DM Sans bundled as a file, a three-hue gradient
  border per card state, today's tinted chips, columns as trays and a Board and Archive switch in the
  top bar.
- **Drawer:** a drawer docked beside the board was picked first and dropped. With many rounds its file
  tabs pushed the document down, and it left room for two and a half columns. The drawer keeps today's
  shape, with the file list down its left side, and only takes the new styles.
- **Contrast:** the tables in `DESIGN.md` are computed from the token values, tints included. The
  lowest figure is 4.8 in dark and 4.6 in light. Today's `--faint` and the done card's `opacity: .72`
  are under 4.5.
- **Review:** `/code-review` found that trays left eight chips less spare room than the seven-reviewer
  browser test asks for, that `Res 10` no longer fit its label at 11px, and that a `fonts/` subfolder
  under `factory/dashboard/` breaks the manifest test. So the column minimum goes to 376px, the label
  to 40px, and step 14 puts the font flat in `factory/dashboard/`.
- **Resolver chip:** lower case, by one CSS rule on the resolver row. The board's label is unchanged.
- **Logo:** no new image. On light it is inverted and multiplied.
- **For step 14:** the mockup's class names are the page's own. It changes the tests that pin 360px and
  38px.

## 2026-12-22: The mockup's archive view matches the built page

Step 12's mockup drew the archive before step 11 was merged, so its archived cards were bare. Done by
hand in the owner's session, after #482. `mockup.html` and `DESIGN.md` only: the page is step 14's.

- **Cards:** the archive view now shows eight archived jobs as `/archived-jobs` draws them: the PR
  status chip, the build and round chips, a resolver row, a rejected job with a closed PR, and the end
  date. They are not the jobs in the board's Done column, since a job is in one view only.
- **Grid:** the minimum track goes from 320px to 354px, a card's width in a 376px column. Measured in
  the mockup, eight chips wrap to two lines in a 320px card and fit one line at 354px.
- **Names:** the mockup uses the page's own `board archive`, `archived`, `archive-grid`, `card-act` and
  `ended`, and the buttons are named with the job's id (`Unarchive 152-DSB-6-one-pr-status`), as the
  browser tests of step 11 expect. `DESIGN.md` had `grid` and "Archive job 158".
- **Parts:** two new ones, the empty archive and the status line of an archive request, running and
  failed.
- **Left for step 14:** the page has one `view-link` whose text the tests pin (`Archive (1)`, `Board`),
  shows the repo name in the header and writes `0 running` in the archive's totals. The mockup has a
  two-link switch, no repo name and `8 archived`. Step 14 has to pick one for each.

## 2026-12-23: Step 13, light mode (#486)

The dashboard has a dark and a light theme, from the colour tokens of `DESIGN.md`, and a header
toggle the browser remembers.

- **Tokens:** `dashboard.css` opens with two blocks, `:root` for dark, the default, and
  `:root[data-theme="light"]`. Each holds all 30 colour variables of `DESIGN.md`, the 14 old names and
  the new `--btn`, `--btn-text`, `--scrim`, `--glow` and `--grad-*`, plus `color-scheme`. Only
  `--scrim` is used yet: the others wait for step 14.
- **Theme script:** `factory/dashboard/theme.js` sets `data-theme` on `<html>` from the stored choice,
  or from the system setting when there is none or storage is blocked. It is a classic script in
  `<head>`, so it runs before the body paints and the page never flashes the other theme, while the
  page keeps no inline script.
- **Toggle:** a 32px button at the right of the header, styled like the drawer's close button, with
  the moon or sun icon of the mockup and the name "Switch to light theme" or "Switch to dark theme".
  A click or Enter flips the theme and stores it, so it beats the system setting on later visits. The
  archive is the same page, so it has the toggle too.
- **Logo:** in light it takes `filter: invert(1)` and `mix-blend-mode: multiply`, so the black letters
  sit on the page. Dark keeps `lighten`.
- **Scrim:** its last literal colour moved into `--scrim`, and a source test now fails on any hex,
  colour function or basic colour name below the token blocks.
- **Tests:** source tests for the two blocks, the colour scan and its self-check, and the classic
  script in `<head>`; browser tests in `tests/test_dashboard_browser_theme.py` for both system
  settings, a click and Enter with a reload, the logo, and the archive.
- **Review, round 1:** the adversarial review found that Back from the archive showed the board in
  the theme from before a toggle, as the browser restored the page without running its script. The
  script now applies the stored choice again on a restored page. The colour scan also reads a
  declaration after a nested rule, and new tests cover every token value, an unknown or blocked
  stored choice, the scrim and the toggle's focus ring.

## 2026-12-23: Step 14, the redesign (#487)

The board, the cards, the chips, the drawer and the archive take the look of `DESIGN.md` and
`mockup.html`, in both themes. The server, `board.json` and how the drawer behaves did not change.

- **Font:** DM Sans is copied to `factory/dashboard/dm-sans-latin.woff2` with its licence as
  `dm-sans-OFL.txt`, both in `manifest.json`, and loaded by one `@font-face` with a relative URL. The
  page still fetches nothing from another server.
- **Tokens:** the type, spacing and shape variables sit in a third `:root` block after the two
  colour blocks, so the colour tests still read exactly 30 names in each. Every 10px and 10.5px text
  went up to `--text-xs`, 11px.
- **Top bar:** the logo, the version and the repo name, then the Board / Archive switch, then on the
  right the totals, the status line and the theme toggle. The totals left the footer, which keeps
  the three commands.
- **Columns and cards:** columns are trays at least 376px wide, and the arrows between them are
  gone. The live, approved, needs-human and needs-info cards have a gradient border, and the last
  three a glow. A done card keeps full opacity and mutes its title. The card the drawer shows has the
  class `open`, set again after each redraw.
- **Chips and buttons:** chips are a little rounder at 11px, the round label is 40px, and the PR
  status chip is a pill, with a `merged` class for Merged. The theme toggle, the drawer's close
  button and a card's archive button share one round `icon-btn` style, with the mockup's icons. The
  close button's `×` became an icon.
- **Drawer:** a 2px state line along its top takes the open card's gradient, and the file rows show
  their tone as a dot, a square, a diamond or a hollow ring.
- **Choices left to this step:** the switch is the mockup's two links, `#view-board` and
  `#view-archive`, as the intake named the switch and the design draws two links. The repo name
  stays in the top bar, since the README says the config `name` shows on the dashboard and an owner
  with several projects tells their dashboards apart by it. The archive's totals read `<n> archived`,
  as the mockup shows, in place of a running count that is always zero there.
- **Tests:** the source tests pin 376px and 40px, check that no text is under 11px with a
  self-check, and that the stylesheet has one `@font-face` naming the bundled file. New browser
  tests check each card state's markers in both themes, the font and same-origin resources, the icon
  buttons' names and icons, and the open card. The seven-reviewer fit runs in both themes. The
  archive and theme tests use the switch in place of the old `#view-link`.
- **Still to do:** the owner retakes `docs/assets/dashboard.png`.
- **Review, round 1:** the adversarial review showed that a long archive total (four-figure cost, tens
  of millions of tokens) made the phone page scroll sideways, now that the totals sit in the top
  bar. On a phone the totals now wrap at their spaces. New tests cover that case, the Merged PR
  chip's tone, the drawer state for each card state and for a card without one, and the card
  transition under reduced motion.

## 2026-12-24: Step 14a added, card links, one working pulse and a currency toggle

- **Added:** step DSB-14a, a follow-up to step 14, from six changes the owner asked for after using
  the redesigned page.
- **Why:** the status chip sat between the PR link and the tour link, the tour showed only in the
  drawer, a working reviewer chip looked almost like one not started, and the owner reads costs in
  euro.
- **One step:** the six changes touch the same few dashboard files, and dashboard steps run one at
  a time, so two steps would mean two serial jobs that each stop at `needs-human`.
- **The server finds the tour.** `board.py` puts the tour's path on the card, so the board keeps
  its one request per poll and the drawer's `HEAD` lookup goes.
- **Tokens:** the card shows the bare figure and the header total reads `1.2M tokens`, lower case.
- **One working look:** a working gate or reviewer chip takes the builder badge's blue pulse.
  Dashed only means not started, and the breathe animation is deleted.
- **The rate is a config key,** `dashboard.eur_per_usd`, read by the server. No live rate: the
  dashboard makes no outside request. Without a usable key the page shows dollars and no toggle, so
  a project that updates sees no change. `templates/config.json` ships `0.92`.
- **The toggle** sits beside the theme toggle, is remembered by the browser and is euro until the
  owner chooses. `job.json` and the reports stay in dollars.
- **Drawer times, added on the owner's review of the plan PR:** Started and Ended read
  `DD/MM/YYYY HH:MM:SS` on a 24-hour clock, in local time, whatever the browser's locale. The
  archive card's `ended` date was not asked for and stays as it is.
- **Review of the row:** the fixture board gets a tour file and a rate, so the reviewers see the
  tour link and the toggle. The tour path is built only from a `pr` that is a positive int, in any
  stage. The mockup stays step 12's record. A working chip and a `bad` chip differ by colour and
  tooltip under reduced motion, as the builder badge already does.
- **Second review of the row:** the test harness copies the real config, so it now drops the rate
  key and each currency test writes its own. The drawer-times check names its two times in the test
  machine's timezone and forbids `toLocale` in `drawer.js`, so it passes on any machine.

## 2026-12-24: Step 14a, card links, one working pulse and a currency toggle

- **Built:** the card and the drawer draw one link row, `Issue #<n>`, `PR #<n>`, `PR Tour`, then the
  PR status chip, and the row wraps on a narrow card. `board.py` gives each card a `tour` path when
  the job folder has `pr-tour/tour-<pr>.html` for a `pr` that is a positive int, in any stage, so
  `findTour`, `tours` and the page's `HEAD` request are gone. The card's token figure is bare and
  the header total ends `tokens`. A working gate or reviewer chip takes the `stage-run` class, and
  `.chip.wait` and `breathe` are deleted. The drawer formats its times by hand as
  `DD/MM/YYYY HH:MM:SS`.
- **Rate and toggle:** `dashboard_server.py` reads `dashboard.eur_per_usd` from the config on each
  `GET /board.json` and adds it to both views, `null` when it is unusable. The toggle's logic lives
  in `board.js` (the formatting) and `main.js` (the button and storage), with no new module. A click
  redraws the board from the last `board.json` and refreshes an open drawer.
- **Calls made:** the toggle starts `hidden` in the HTML and shows once a `board.json` with a rate
  arrives, and `.icon-btn[hidden]` keeps it hidden, as `.icon-btn` sets its own `display`. The icon
  button test now expects text, not an svg, on the currency toggle. At 360px the board's total,
  longer with `tokens`, wraps at its spaces as the phone layout already lets it, so the phone header
  test expects one line for it only at 390px. The every-card browser test clicks each card's title,
  since the middle of a Done card can now be its `PR Tour` link.
- **Checks:** the board, server and source-text tests and every dashboard browser test pass.
- **Still to do:** the owner adds `eur_per_usd` to the `dashboard` block of the protected
  `factory/config.json` and retakes `docs/assets/dashboard.png`.
- **Review, round 1:** the adversarial review showed that a whole-number `eur_per_usd` too big
  for a float raised `OverflowError` and stopped every `GET /board.json`. It now counts as no rate.
  The mutant review asked for a test of a config removed while the server runs. New tests also
  cover a stored currency other than `eur` or `usd` and the toggle's redraw before the next poll.
- **Review, round 2:** the adversarial review showed that a config nested too deep for Python's
  json parser raised `RecursionError` and stopped `GET /board.json`. That error now gives no rate too.

## 2026-12-24: Step 14b added, one config reader and working-chip fixtures

- **Added:** step 14b, from the follow-up report on job 168 (step 14a, PR #503). It puts the
  server's two config readers behind one `read_config()` that returns `None` on `OSError`,
  `ValueError` or `RecursionError`, adds fixtures that show a working gate chip and a working
  reviewer chip, and gives the 14a row its PR number.
- **Why:** `read_cache_seconds()` still let a `RecursionError` through, so a config nested too deep
  stopped the dashboard at startup, while `read_eur_per_usd()` caught it. One reader keeps the two
  error lists from drifting apart. Every UX and UI review of 14a had to edit a temp copy of the
  fixtures to see the new pulse on a gate or reviewer chip.
- **Decisions:** the shared reader lives in `dashboard_server.py` only; `repo()` in `board.py`
  already catches these errors and reads another path. A new `012-gate` job shows the working gate
  chip, and `006-review` gets a third reviewer with no review file to show a working reviewer
  chip, keeping the board's only CHANGES chip; no one job can show both. The owner has added `eur_per_usd` to `factory/config.json`, so the 14a Needs the
  owner line keeps only the screenshot, which public-prose step 6 retakes anyway.

## 2026-12-24: Step 14b, one config reader and working-chip fixtures

- **Built:** `dashboard_server.py` reads `config.json` in one place, `read_config()`, which returns
  `None` on `OSError`, `ValueError` or `RecursionError`. `read_cache_seconds()` and
  `read_eur_per_usd()` pass its answer to `cache_seconds()` and `eur_per_usd()`, so the dashboard
  now starts with a config nested too deep to parse and uses 60 seconds and no rate. A new
  `012-gate` fixture shows a working gate chip, and `006-review` gets an `adversarial` reviewer
  with no review file, which shows a working reviewer chip beside the code PASS and spec CHANGES
  chips. The 14a row carries its PR number.
- **Tests:** a unit test patches `FACTORY` to a temp folder with a config nested 200000 levels deep
  and reads `None` and 60. A server test writes that config before the start and reads 200 and a
  `null` rate. A browser test finds the working gate chip on `012-gate` and the working `adv` chip
  on `006-review`. The fixture counts move from 11 to 12 jobs and from 7 to 8 running.
- **Calls made:** `012-gate` has a `build.md` that reads `STATUS: READY`, as a job that reached the
  gate would, and no `round-1/` folder, since the gate chip comes from the job's round alone.

## 2026-12-28: Step 15 added, sandboxed job files and four small page fixes

- **Why:** the owner had the follow-ups from jobs 151 to 159 checked against the code. Five were
  real and small: the sandbox header covered only tour pages, a failed poll replaced the drawer's
  document with a note, the status line's errors were not announced, the archive had the board's
  tab title, and `/` listed `factory/`.
- **Decided:**
  - The sandbox covers every path under `jobs/`, not a list of file types. A list would miss the
    next type a browser runs, and the page reads its reports with `fetch`, which the header leaves
    alone. Security review of step 10 named only the archive write; a script on the origin can
    also read every job file.
  - The status line itself gets no `aria-live`, because it shows a new time on every poll. A hidden
    element takes the errors.
  - `/` serves the page and does not redirect, as `/archived-jobs` does.
- **Checked and left out:** `findTour` is gone since 14a, the redesign brought the notes and neutral
  chips above 4.5 to 1, and a pending request already shows on the status line. The fixed waits in
  the browser tests check that nothing happens, so a slow machine can't make them fail. The slow
  PR refresh pass and the answers it never drops cost too little to plan. `MERGE IT` beside a
  Conflict chip is this plan's own decision.
- **Open:** where focus goes after an archive from the keyboard. The owner left it open.
- **Order:** step 15 and IMP-9 change the same two server files, so they run one at a time.
- **The plan PR's review found two gaps in step 15, fixed in the row:** the sandbox check ignores
  letter case and covers folder listings, with the one existing assertion that says otherwise
  named, and a second failed request with the same message is announced again.
- **A second review found one more gap in step 15, fixed in the row:** an existing drawer test
  waits for the file's text after a failed poll, which the kept document shows at once. The row
  names it and says how it changes.

## 2026-12-29: Step 15, sandboxed job files and four small page fixes (#587)

- **Built:** `end_headers` in `dashboard_server.py` sends the sandbox header when the first part of
  the resolved path is `jobs`, and `TOUR_PAGE` and `is_tour_page` are gone. `/` serves the page as
  `/archived-jobs` does. In `drawer.js` a failed refresh keeps the open file's text and puts one
  `.refresh-error` note above it, which the next good refresh removes. `main.js` writes the status
  line's errors to a new hidden `#announce` element and sets the archive's tab title.
- **Tests:** the header is checked on every kind of path under `jobs/` and on the paths outside it,
  with `GET` and `HEAD`. The browser tests scroll a long file, fail its polls by the file request and
  by the job request, and check the text's elements and `scrollTop`. A recorder on `#announce` checks
  each write to it. With the sandbox line removed the new header test fails. The new branches were
  flipped one by one, and a test failed for each.
- **Calls made:** the path is compared with `casefold()`, because a case-insensitive macOS disk also
  opens `jobs` spelled with a long s. `.doc` turns scroll anchoring off, or the browser would move
  `scrollTop` when the note comes and goes. `openText` is now set after the document is drawn, so a
  draw that fails isn't taken for a file that is on screen.
- **Existing tests changed:** the tour page test's `/jobs/001-x/pr-tour/` moved to the sandboxed
  list, and `test_the_next_good_poll_redraws_the_open_file_after_its_fetch_failed` waits for the note
  to go.
- **Review, round 2:** the adversarial review showed that when the open file was deleted and the next
  file couldn't be drawn, the deleted file's text stayed under the next file's name. The drawer now
  drops the text when the open file changes, so the note stands alone.

## 2026-12-29: step 15a planned

The recheck of step 15's job left three follow-ups, and the owner asked for them as one step. The main one is older than
that job: the server answers a `GET` for any `Host`. A web page that points its own domain name at 127.0.0.1 (DNS
rebinding) counts as the dashboard's own origin, so it can read the board and every job file. The sandbox header doesn't
stop a `fetch`, and the `Origin` check covers only `POST`.

Decisions of the round:

- **One PR, not two.** The `Host` check could have gone first on its own. The three stay together, as step 15's fixes did.
- **Exactly one `Host`,** `127.0.0.1:<port>` or `localhost:<port>`, on every method. A missing or repeated one is refused.
- **No argument that starts with `-` is a project path.** `--help` used to start a server that never ended.
- **The note over a kept document says the text may be out of date** and stays visible while scrolled. Since step 15 the
  old text stays on screen after a failed refresh, and a reader who has scrolled down doesn't see the small grey note.
- **Order:** after step 15's PR (#587), whose code it changes.
- **The plan PR's review found two gaps, fixed in the row.** The server would have answered at `localhost` and still
  refused to archive from there, because the `Origin` check knew only 127.0.0.1: the `Origin` must now match the
  request's `Host`. The sticky note had no background, so the document's text would have shown through it.
