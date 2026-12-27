VERDICT: PASS

## Summary
- Round 3 changes only `tests/test_dashboard_browser_archive.py`. The source diff (`main.js`, `board.js`, `drawer.js`, `dashboard.css`, `dashboard.html`) is the same as at round 2's 43830bf. I attacked the full change again anyway.
- I rewrote and reran round 2's attacks: clearing on start, overlapping requests, and no sideways scroll at 360px on both views. All pass.
- New attacks: a double-click on an archive button (two POSTs on one record at once), archiving the job whose drawer is open, and the keyboard order on the archive page. Nothing broke.
- Round 1's REASONED point still stands and still does not block: focus falls to `<body>` after a keyboard archive. No criterion decides it.
- The builder's 16 tests pass, both run on their own and inherited by my test class.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- **Clearing on start (requirement 5), round 2 rerun.** A stub `job` refuses with `job: first refusal`. Then a passthrough stub runs the real `job` after a 3 s delay. 0.3 s after the second click, `#status` has class `status` and no longer holds the old message.
- **Overlapping requests, round 2 rerun.** Request A on `010-merged` waits 3 s and then gets refused. Request B on `011-rejected` starts 0.3 s later and succeeds. Five seconds on, the status line shows `slow refusal` in the error style. A was the last answer to arrive, and a success never touches `actError`, so this is correct.
- **Double-click on `Archive 010-merged` (new).** The server is a `ThreadingHTTPServer`, so both POSTs run `job archive`. The second one either archives or reports "already archived: skipped" and exits 0, so both answers are 2xx. The card leaves the board, `job.json` has `archived`, the status line goes back to the normal line on the next poll, and the drawer stays closed. A double-click therefore shows no false error.
- **Archiving the job whose drawer is open (new).** With the drawer open on `010-merged`, I clicked its archive button. The card left the board, and the drawer stayed open with the same `#d-title`. `#d-doc` showed no `HTTP` error, because `job/<id>.json` still serves an archived job. The status line was clean.
- **360px, round 2 rerun.** With one card archived, `scrollWidth <= innerWidth` holds on both the board and the archive.
- **Archive page keyboard order.** The first Tab lands on `#view-link`, so the link back to the board can be reached by keyboard. Each unarchive button's `aria-label` reads exactly `Unarchive 010-merged`.
- **Reading the code (nothing new since round 2).**
  - `render`'s `cards` changed from `.map(card)` to `(j) => card(j)`, so the array index is never passed as `archive`.
  - `ARCHIVE` is fixed for the life of the page, so the `className` set only when `lastRender` changes cannot get stale.
  - `actError` is read after the poll's awaits.
  - The drawer's click and keydown listeners both skip `[data-job] button`.
- **Focus after a keyboard archive (round 1 REASONED, left open).** Focus is still `BODY`. The owner decides whether it should move somewhere else. It does not block.

## Where I ran
- Worktree: .worktrees/159-DSB-11-archive-and-unarchive-adversarial (at 5fc8f0a, now removed)
- Ran: `python3 -m unittest tests.test_adv_archive -v` → 39 tests, OK, in 135 s. That is my 7 tests, plus the builder's 16 inherited by my class, plus the builder's 16 run again in their own class. My tests:
  - `test_old_error_is_cleared_when_the_next_request_starts`
  - `test_overlapping_requests_slow_failure_then_fast_success`
  - `test_double_click_archive_sends_two_posts_and_status_ends_clean`
  - `test_board_and_archive_at_360px_have_no_horizontal_scroll`
  - `test_archive_the_job_whose_drawer_is_open`
  - `test_archive_with_html_id_in_unarchive_label`, which printed `FIRST TAB view-link`
  - `test_focus_after_keyboard_archive`, which printed `FOCUS BODY` (an observation, no assertion)
- No test: factory/dashboard.html, factory/dashboard/drawer.js → no change since round 1, and the tests above cover them.
- No test: docs/dashboard/DEVLOG.md, docs/dashboard/PLAN.md, README.md → prose, no behaviour.
