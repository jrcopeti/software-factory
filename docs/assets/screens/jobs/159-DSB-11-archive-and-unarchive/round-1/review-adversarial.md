VERDICT: CHANGES

## Summary
- Attacked the new status-line rule, the no-drawer rule (click, Enter, Space), the view switch, the archive grid, the 360px board layout, double requests and focus after an archive.
- Broke one: when a new archive or unarchive request starts, the old failure message stays on the status line. Only the stored value is cleared, so the text stays up until the next poll draws, up to `POLL_MS` later. If the retry fails with the same text, nothing on the line changes.
- Reasoned one: after a keyboard archive, focus falls to `<body>` when the card is redrawn away. The criteria don't decide what should happen to focus.
- Everything else held: the 9 builder tests pass, double archive is idempotent on the server (200, "skipped"), and the board at 360px does not scroll sideways.

## Caused by this change
1. [build] [PROVED] An old failure message is not cleared when the next request starts. Spec requirement 5 says: "The message stays on the status line through later polls until the next archive or unarchive request starts, and then it is cleared." `act()` in `factory/dashboard/main.js` (the line `actError = null` at the start of `act`) only resets the variable. The `#status` DOM keeps the old error until the next poll redraws it.
   Test (in `tests/test_adv_archive.py`, a subclass of `DashboardArchiveBrowserTest` with its `click`/`serve`/`open_board`/`wait_for`/`eval` helpers and `STATUS` from `tests/test_dashboard_browser_archive.py`):
   ```python
   import time
   from tests.test_dashboard_browser_archive import DashboardArchiveBrowserTest as Base, STATUS, CARDS

   # First call fails with a message, every later call waits 3 s and exits 0.
   FLAKY_JOB = '''import sys, time, pathlib, json
   marker = pathlib.Path(__file__).with_name("called")
   if not marker.exists():
       marker.write_text("1")
       sys.exit("job: first refusal")
   time.sleep(3)
   sys.exit(0)
   '''

   class Adv(Base):
       def test_old_error_is_cleared_when_the_next_request_starts(self):
           """Spec req 5: the message stays until the next request starts, and then it is cleared."""
           (self.repo / "factory" / "bin" / "job").write_text(FLAKY_JOB)
           self.serve()
           self.open_board()
           self.click("Archive 010-merged")
           self.wait_for(STATUS, lambda s: "first refusal" in s["text"], "first failure")
           self.click("Archive 010-merged")
           time.sleep(0.3)
           self.assertNotIn("first refusal", self.eval(STATUS)["text"])
   ```
   Command: `python3 -m unittest tests.test_adv_archive -v`.
   Input: one failed archive, then a second click while the slow request is still running. Expected (spec req 5): the message is gone once the second request starts. Actual: `AssertionError: 'first refusal' unexpectedly found in 'first refusal'`.
   Damage: for up to one poll interval after a retry, the owner sees the previous failure as if it were the retry's result. When the retry fails with the same text, the line never changes, so there is no sign that the retry ran. Fix: clear the status line in `act()` when it starts (for example, write the normal or a neutral line), not only `actError`.
2. [build] [REASONED] Keyboard focus is lost after archiving or unarchiving with the keyboard. Where: `factory/dashboard/board.js` `render()` (`$('board').innerHTML = html`), reached after `act()` in `factory/dashboard/main.js`. Why: a test that focused `Archive 010-merged`, pressed Enter and waited for the card to leave found `document.activeElement` was `BODY`. A keyboard or screen-reader user who archives several Done cards has to Tab back from the top of the page after each one. Requirement 4 and criterion 4 make the buttons keyboard-operable, which makes this case possible. Not proved because: no criterion or repo rule says where focus should go after the card leaves, so the expected value would be my own guess (the next card, the column, the status line). Check: the owner decides whether focus should move somewhere defined after a successful action, or whether that waits for a later step.

## Found, not caused by this change
None.

## Hunted, nothing broke
- No-drawer rule: a click on the SVG child of the button (`closest` works on SVG elements), and Enter and Space on the focused button, do not open the drawer. A click on the title, and Enter on the focused card, still open it in both views (builder tests plus a reading of `drawer.js`). The `[data-job] button` exclusion leaves the drawer's own `.file` buttons alone, because the drawer is not inside a `[data-job]`.
- Double or repeated archive: `cmd_archive` skips a job that is already archived and exits 0, so a second click within the poll gap returns 200 and shows no false error.
- Races between `act()` and `poll()`: the threaded server keeps polling during a POST. `actError` is read after the poll's awaits, so a failure that lands mid-poll still shows. A poll fetch error still overrides it, as the spec wants, and the next good poll restores it.
- Error parsing: a non-JSON body or a missing or empty `error` falls back to `HTTP <status>`, a network error gives its `message`, and the text is escaped (builder test checks `<b>nope</b>` stays text).
- Archive grid: the end date is escaped, and the empty marker, the server's order, the footer over the view's jobs and tokens and the `lastRender` class switch all held.
- Board view at 360px with the new buttons: `scrollWidth` 360 equals `innerWidth` 360, and every card's content fits (`scrollWidth <= clientWidth`).
- Header link: the relative `archived-jobs` and `dashboard.html` resolve correctly from both paths. The server ignores the query string on `/archived-jobs`.
- Only `merged` and `rejected` reach Done (`board.py` COLUMNS), which matches `require_finished`, so no Done card gets a button that always fails.

## Where I ran
- Worktree: .worktrees/159-DSB-11-archive-and-unarchive-adversarial
- Ran: `python3 -m unittest tests.test_adv_archive -v` → 12 tests: the builder's 9 pass, plus 3 of mine. `test_old_error_is_cleared_when_the_next_request_starts` FAILED. `test_board_view_at_360px_has_no_horizontal_scroll` passed (scroll 360 <= 360). `test_focus_after_keyboard_archive` printed `FOCUS BODY#`, which is the evidence for finding 2.
- No test: factory/dashboard.html → one added `<a>`, exercised through the header-link tests.
- No test: factory/dashboard/dashboard.css → exercised only through the 360px and 1280px layout checks above.
- No test: docs/dashboard/PLAN.md, docs/dashboard/DEVLOG.md, README.md → prose, no behaviour.
