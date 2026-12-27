VERDICT: CHANGES

## Summary
- Reviewed 2bd435e7d8e1813c8e2c0b9c111248fa09878109
- Static pass: the happy paths are well covered: buttons only on Done cards, the round trip, keyboard use, no drawer, a 409 message kept through polls, the header link and the layout. Nothing tests the rest of the failure rule (the message clears when the next request starts, the `HTTP <status>` fallback), what an archive card shows when `ended` is missing, that board cards stay without an end date, or that the archive keeps the server's newest-first order.
- Ran 10 mutants in `factory/dashboard/main.js`, `board.js` and `drawer.js`: 4 killed, 6 survived.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] A failed request's message never clears when the next request starts. Mutant: factory/dashboard/main.js:54, `actError = null` at the top of `act()` → dropped. Input: archive `010-merged` while `bin/job` refuses (409, `job: <b>nope</b>`), then restore a working `bin/job` and archive `011-rejected`. Wrong output it allows: the second archive succeeds and the card leaves the board, but the status line shows the old `<b>nope</b>` error on every poll until a reload, and never returns to `jobs/ · <time>`.
   Assert: after a failed request, a later request that succeeds puts the status line back to its normal `jobs/ · <time>` line, without the `error` class, on the next poll.
2. [build] [SURVIVED] The `HTTP <status>` fallback for an answer with no `error` string is untested. Mutant: factory/dashboard/main.js:59, `` `HTTP ${res.status}` `` → `` `HTTP` ``. Input: a POST answered 404 or 500 with a body that has no `error` field, or one that is not JSON. Wrong output it allows: the status line shows a bare `HTTP` (or any other wrong text) and the owner can't tell what went wrong.
   Assert: when the answer is not 2xx and its body has no `error` string, the status line shows `HTTP <status>` with the real status code, in its error style.
3. [build] [SURVIVED] Board cards can show an end date. Mutant: factory/dashboard/board.js:108, `archive && job.ended ?` → `job.ended ?`. Input: the fixture board view, where `010-merged` and `011-rejected` have `ended`. Wrong output it allows: Done cards on the board gain an `ended <date>` span, which changes the board view's layout and breaks the "board view unchanged" requirement.
   Assert: on the board view, no card shows an end date (no `.ended` element). Only archive cards do.
4. [build] [SURVIVED] An archived job with no `ended` shows a broken date. Mutant: factory/dashboard/board.js:108, `archive && job.ended ?` → `archive ?`. Input: an archived job whose `job.json` has no `ended`. Wrong output it allows: the card shows `ended Invalid Date` where the spec says it should show nothing.
   Assert: an archive card for a job with no `ended` shows no end-date text.
5. [build] [SURVIVED] The archive's order is not checked. Mutant: factory/dashboard/board.js:143, `board.jobs.map(...)` → `board.jobs.slice().reverse().map(...)`. Input: two archived jobs with different `ended` times. Wrong output it allows: the archive lists the oldest-ended job first, when it should follow the server's newest-first order.
   Assert: with two archived jobs whose `ended` times differ, the archive's cards come newest `ended` first.
6. [build] [SURVIVED] The failure message does not have to show right away. Mutant: factory/dashboard/main.js:61, `showError(actError)` at the end of `act()` → dropped. Input: click `Archive 010-merged` while `bin/job` refuses. Wrong output it allows: the error shows only at the next poll, up to `POLL_MS` later, and the status line keeps the normal line in between. The tests' 20 s `wait_for` hides the delay.
   Assert: the status line shows the server's message right after the request's answer arrives, before the next poll (for example, checked with the poll held back or within a window shorter than the poll interval).

## Mutants
- factory/dashboard/main.js:54: `actError = null` → dropped. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived
- factory/dashboard/main.js:59: `` `HTTP ${res.status}` `` → `` `HTTP` ``. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived
- factory/dashboard/main.js:36: `if (actError !== null) {` → `if (false) {`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_a_failed_request_shows_its_escaped_message_through_later_polls)
- factory/dashboard/board.js:92: `if (!archive && !done) return ''` → `if (!archive && done) return ''`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (9 tests)
- factory/dashboard/board.js:108: `archive && job.ended ?` → `job.ended ?`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived
- factory/dashboard/board.js:108: `archive && job.ended ?` → `archive ?`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived
- factory/dashboard/drawer.js:121: `cardEl && !e.target.closest('[data-job] button') && (` → `cardEl && (`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_enter_archives_and_space_unarchives_and_neither_opens_the_drawer)
- factory/dashboard/board.js:155: `className = archive ? 'board archive' : 'board'` → `className = 'board'`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed (test_the_archive_shows_one_card_per_row_at_360px_and_more_at_1280px)
- factory/dashboard/board.js:143: `board.jobs.map(...)` → `board.jobs.slice().reverse().map(...)`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived
- factory/dashboard/main.js:61: `showError(actError)` after the try in `act()` → dropped. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. survived

## Judged claims
None.

## Notes
- The network-error branch of `act()` (`actError = err.message`, main.js:61) is never reached by a test. Rating 5.
- No test has an error message and `board.problems` at the same time, so nothing checks that the request's error wins over the problems line. Rating 4.
- `encodeURIComponent(id)` in the POST URL is only exercised with plain slug ids, so dropping it would be equivalent for every fixture. Rating 3.
- The test `test_a_failed_request_shows_its_escaped_message_through_later_polls` uses a fixed `time.sleep(4.5)`. That is fine for "through polls", but it depends on `POLL_MS` staying under about 2.2 s. Brittle if the poll interval grows. Rating 3.
- The CSS rules (`.board.archive .col { min-width: 0 }`, `.archive-grid`) got only the layout test. No mutant was planted in CSS.

## Where I ran
- Worktree: .worktrees/159-DSB-11-archive-and-unarchive-mutant
- Ran: `python3 -m unittest tests.test_dashboard_browser_archive` on the unmutated tree → 9 tests OK (92.5 s)
- Ran: main.js:54 mutant → OK, survived
- Ran: main.js:59 mutant → OK, survived
- Ran: main.js:36 mutant → FAILED (failures=1), killed
- Ran: board.js:92 mutant → FAILED (failures=9), killed
- Ran: board.js:108 (`job.ended ?`) mutant → OK, survived
- Ran: board.js:108 (`archive ?`) mutant → OK, survived
- Ran: drawer.js:121 mutant → FAILED (failures=1), killed
- Ran: board.js:155 mutant → FAILED (failures=1), killed
- Ran: board.js:143 mutant → OK, survived
- Ran: main.js:61 mutant → OK, survived
- No mutant: factory/dashboard/dashboard.css → CSS only got the static pass. The archive layout rules are covered by the 360/1280 px test, and the board.js:155 mutant that turns them off was killed.
- No mutant: factory/dashboard.html → a static `<a id="view-link">` with no logic. The header link test covers it.
- No mutant: tests/test_dashboard_browser_archive.py → test code. Its code under test is mutated above.
- No mutant: README.md, docs/dashboard/PLAN.md, docs/dashboard/DEVLOG.md → Markdown, never mutated.
- After each mutant the line was restored with `git checkout` and `git status --porcelain` was empty. The scratch worktree has been removed.
