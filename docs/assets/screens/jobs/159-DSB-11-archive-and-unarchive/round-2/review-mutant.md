VERDICT: CHANGES

## Summary
- Reviewed 43830bf44b0c956910a4297406b4760a35377eca
- I replanted all 6 survivors from round 1, and the new tests kill every one of them. `build.md` has no equivalent claims.
- Static pass on the lines changed since 2bd435e: the clear-on-start reset and `actButton` are well covered. Nothing tests the problems line when there is more than one problem. Nothing tests the round-2 phone header fix either: the builder checked it by hand at 390px and wrote no test.
- I ran 8 new mutants: 5 killed, 3 survived (one in `main.js`, two in `dashboard.css`).
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] The status line shows only the first of several board problems. Mutant: factory/dashboard/main.js:39, `showError(board.problems.join(' · '))` → `showError(board.problems[0])`. Input: a jobs folder with two broken jobs, for example two folders whose `job.json` is `{`, so `board.problems` has two entries. Wrong output it allows: the status line names only the first broken job. The owner can't tell from the header that a second job is broken too.
   Assert: with two board problems, the status line has the error class and its text holds both problem messages, joined by ` · `.
2. [build] [SURVIVED] On a phone, the header link can break in the middle of its text. Mutant: factory/dashboard/dashboard.css:47, `.view-link { … white-space: nowrap; }` → the `white-space: nowrap` dropped. Input: the board at a 390px (or 360px) wide viewport. Wrong output it allows: `Archive (n)` wraps over two lines, which is the round-1 UI finding that this round says it fixed.
   Assert: at a 360px or 390px wide viewport, `#view-link`, `#repo` and `#status` are each one line high (their `getBoundingClientRect().height` equals one line), and the page has no horizontal scroll.
3. [build] [SURVIVED] On a phone, the header items don't wrap as whole items. Mutant: factory/dashboard/dashboard.css:271, `header .meta { flex-wrap: wrap; justify-content: flex-end; }` → removed. Input: the board at a 390px wide viewport, with a long repo line or a status error. Wrong output it allows: the link, the repo and the status squeeze into one row and break inside their text, or they overflow the header.
   Assert: the same narrow-viewport check as finding 2. Each header item is one line high, and the items that don't fit move to their own row.

## Mutants
- factory/dashboard/main.js:54: `actError = null` → dropped (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_a_success_after_a_failure_puts_the_normal_line_back_on_the_next_poll)
- factory/dashboard/main.js:62: `` `HTTP ${res.status}` `` → `` `HTTP` `` (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_an_answer_with_no_error_shows_its_http_status_and_a_network_failure_its_message)
- factory/dashboard/board.js:108: `archive && job.ended ?` → `job.ended ?` (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_only_done_cards_have_an_archive_button_and_archive_cards_only_an_unarchive_one)
- factory/dashboard/board.js:108: `archive && job.ended ?` → `archive ?` (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_the_archive_lists_newest_ended_first_and_a_job_with_no_end_shows_no_date)
- factory/dashboard/board.js:143: `board.jobs.map(...)` → `board.jobs.slice().reverse().map(...)` (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_the_archive_lists_newest_ended_first_and_a_job_with_no_end_shows_no_date)
- factory/dashboard/main.js:66: `showError(actError)` at the end of `act()` → dropped (replant). Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_a_failure_shows_at_once_and_the_next_request_clears_it_when_it_starts)
- factory/dashboard/main.js:56: `status.className = 'status'` → dropped. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_a_failure_shows_at_once_and_the_next_request_clears_it_when_it_starts)
- factory/dashboard/main.js:57: `` status.innerHTML = `…${esc(kind)} ${esc(id)}…` `` → dropped. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_a_failure_shows_at_once_and_the_next_request_clears_it_when_it_starts)
- factory/dashboard/main.js:39: `showError(board.problems.join(' · '))` → `showError(board.problems[0])`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive tests.test_dashboard_browser`. survived
- factory/dashboard/main.js:39: `showError(board.problems.join(' · '))` → `void 0`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive tests.test_dashboard_browser`. killed (test_a_job_that_fails_to_load_shows_its_error_in_the_status_bar)
- factory/dashboard/board.js:95: `data-act="${verb.toLowerCase()}"` → `data-act="${verb}"`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (12 tests)
- factory/dashboard/board.js:93: `archive ? 'Unarchive' : 'Archive'` → `archive ? 'Archive' : 'Unarchive'`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (13 tests)
- factory/dashboard/dashboard.css:47: `white-space: nowrap` on `.view-link` → dropped. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived
- factory/dashboard/dashboard.css:271: `header .meta { flex-wrap: wrap; justify-content: flex-end; }` → removed. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived

## Judged claims
None.

## Notes
- The pending line `` `${esc(kind)} ${esc(id)}…` `` (main.js:57) uses only plain slug ids in the tests, so dropping `esc` there would make no difference for any fixture. Job ids are slugs, so the risk is low. Rating 2. I planted no mutant there.
- No test shows a request error and `board.problems` at the same time, so nothing checks that the request error wins over the problems line (carried over from round 1). Rating 4.
- The held-poll test reads `#status` right after `click` returns. That works because `act()` resets the line synchronously in the click handler. If the reset ever moved behind an `await`, the test would race instead of failing cleanly. Rating 2.
- The fixed `time.sleep(4.5)` and `time.sleep(2.5)` waits are tied to `POLL_MS`. They get brittle if the poll interval grows (carried over). Rating 3.

## Where I ran
- Worktree: .worktrees/159-DSB-11-archive-and-unarchive-mutant
- Ran: `python3 -m unittest tests.test_dashboard_browser_archive tests.test_dashboard_browser` on the unmutated tree → 23 tests OK (77 s)
- Ran: replant main.js:54 → FAILED (failures=1), killed
- Ran: replant main.js:62 → FAILED (failures=1), killed
- Ran: replant board.js:108 (`job.ended ?`) → FAILED (failures=1), killed
- Ran: replant board.js:108 (`archive ?`) → FAILED (failures=1), killed
- Ran: replant board.js:143 → FAILED (failures=1), killed
- Ran: replant main.js:66 → FAILED (failures=1), killed
- Ran: main.js:56 mutant → FAILED (failures=1), killed
- Ran: main.js:57 mutant → FAILED (failures=1), killed
- Ran: main.js:39 (`problems[0]`) mutant → OK, survived
- Ran: main.js:39 (`void 0`) mutant → FAILED (failures=1), killed
- Ran: board.js:95 mutant → FAILED (failures=12), killed
- Ran: board.js:93 mutant → FAILED (failures=13), killed
- Ran: dashboard.css:47 mutant → OK, survived
- Ran: dashboard.css:271 mutant → OK, survived
- No mutant: tests/test_dashboard_browser_archive.py → test code. The code it covers is mutated above.
- No mutant: README.md, docs/dashboard/DEVLOG.md → Markdown, never mutated.
- No mutant: factory/dashboard/drawer.js, factory/dashboard.html, docs/dashboard/PLAN.md → no change since the last reviewed commit 2bd435e.
- After each mutant I restored the file with `git checkout`, and `git status --porcelain` was empty. The scratch worktree has been removed.
