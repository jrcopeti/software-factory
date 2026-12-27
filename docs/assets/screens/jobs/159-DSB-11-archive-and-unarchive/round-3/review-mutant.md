VERDICT: PASS

## Summary
- Reviewed 5fc8f0ab57c9312825d38d30234badcd9ded8ca2
- Since 43830bf the branch changes only `tests/test_dashboard_browser_archive.py` (3 new tests and the `HEADER` probe). So the new mutants went into the code those tests cover: `main.js:39` and `dashboard.css:47` and `:271`. `build.md` has no equivalent claims.
- I replanted all 3 survivors from round 2, and the new tests kill each one. I ran 3 new mutants: 2 killed, 1 survived. The survivor only drops the right alignment of wrapped header items on a phone. That is cosmetic and the spec doesn't ask for it, so I rated it 3 and put it under Notes.
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- factory/dashboard/main.js:39: `showError(board.problems.join(' · '))` → `showError(board.problems[0])` (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (failures=1)
- factory/dashboard/dashboard.css:47: `.view-link { …; white-space: nowrap; }` → `white-space: nowrap` dropped (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (failures=1)
- factory/dashboard/dashboard.css:271: `header .meta { flex-wrap: wrap; justify-content: flex-end; }` → rule removed (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (failures=2)
- factory/dashboard/main.js:39: `join(' · ')` → `join(', ')`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_the_status_line_names_every_board_problem)
- factory/dashboard/dashboard.css:271: `flex-wrap: wrap;` dropped (`justify-content: flex-end` kept). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_the_header_items_stay_on_one_line_each_on_a_phone, widths 360 and 390)
- factory/dashboard/dashboard.css:271: `justify-content: flex-end` dropped (`flex-wrap: wrap` kept). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived

## Judged claims
None.

## Notes
- Rating 3: on a phone, no test checks that header items moved to a second row stay right-aligned under `.meta { text-align: right }`. The `justify-content: flex-end` mutant survived because the phone test checks only that each item is on one line and that the page doesn't scroll sideways. The spec doesn't say how the header should align, so this is cosmetic. A test could check that the right edge of a wrapped item matches the right edge of `.meta`.
- Rating 2: the long-repo-name test checks only `items[0]` (`#view-link`). That is what it is for, but it can't catch the repo line itself wrapping at 800px.
- Rating 2: `test_the_status_line_names_every_board_problem` builds the expected text from `lib.board.board()`, so both sides share whatever order `board()` gives. That is fine for checking that every problem is shown, but the test would not catch a wrong order.
- Carried over from round 2: no `esc` test for the pending line (rating 2), no test with a request error and board problems at once (rating 4), and the fixed sleeps tied to `POLL_MS` (rating 3, brittle).

## Where I ran
- Worktree: .worktrees/159-DSB-11-archive-and-unarchive-mutant
- Ran: the 3 new round-3 tests on the unmutated tree → 3 tests OK (4.1 s)
- Ran: replant main.js:39 (`problems[0]`) → FAILED (failures=1), killed
- Ran: replant dashboard.css:47 (`nowrap` dropped) → FAILED (failures=1), killed
- Ran: replant dashboard.css:271 (rule removed) → FAILED (failures=2), killed
- Ran: main.js:39 (`join(', ')`) → FAILED (failures=1), killed
- Ran: dashboard.css:271 (`flex-wrap` dropped) → FAILED (failures=2), killed
- Ran: dashboard.css:271 (`justify-content` dropped) → OK, survived
- Ran: a fourth new mutant (`nowrap` → `normal`) was not planted, because its search string matched two lines and my apply script refused it. The run that followed was on the unmutated tree: all 16 tests OK. That makes it a second clean run of the whole file, and I don't count it as a mutant.
- No mutant: tests/test_dashboard_browser_archive.py → test code only. The code it covers is mutated above.
- No mutant: factory/dashboard/board.js, drawer.js, dashboard.html, README.md, docs/dashboard/* → no change since the last reviewed commit 43830bf (and Markdown is never mutated).
- After each mutant I restored the file with `git checkout`, and `git status --porcelain` was empty. I removed the scratch worktree.
