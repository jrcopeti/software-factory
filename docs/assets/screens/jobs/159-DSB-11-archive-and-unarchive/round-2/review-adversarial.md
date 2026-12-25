VERDICT: PASS

## Summary
- I reran both round 1 breaking tests. The proved finding, where an old error was not cleared when the next request started, is fixed: the test now passes.
- I attacked the round 2 changes: `act()` now writes the neutral `<kind> <id>…` line when it starts, the problems branch now goes through `showError`, and the 640px header now wraps.
- I added an attack on overlapping requests: a slow request that fails, with a second request started while it runs. Nothing broke.
- The round 1 REASONED focus point is unchanged: focus still falls to `<body>`. The builder left it open, and no criterion decides it, so it does not block.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- **Clearing on start (spec requirement 5).** This is the round 1 test `test_old_error_is_cleared_when_the_next_request_starts`. It makes one archive fail, then retries with a slow request, and checks `#status` 0.3 s after the retry starts. It now passes: the line changes to `archive 010-merged…` as soon as the retry starts.
- **Overlapping requests.** Request A takes 3 s and then fails with `job: slow refusal`. Request B starts 0.3 s after A and succeeds at once. After both answer, the status line shows `slow refusal` in the error style, and it stays through polls. A really did fail, and it was the last answer to arrive, so showing its error matches the rule. B's 2xx answer does not wipe it, which is correct: a success never touches `actError`.
- **Problems branch.** It now escapes the joined string once (`esc(problems.join(' · '))`) where it used to escape each part. The output is the same, because `esc` maps character by character and ` · ` has nothing to escape.
- **Neutral line text.** `kind` comes from `data-act`, a fixed `archive` or `unarchive`. The id is passed through `esc`. A poll that is already in flight overwrites the neutral line with the normal line or the error line, as the build notes describe. Nothing stale is left behind, because `actError` is read after the poll's awaits.
- **640px header wrap.** At a 360x800 viewport, on both the board and the archive (after one archive), `scrollWidth` 360 <= `innerWidth` 360. The header items keep within the viewport: the view link ends at 138px, the repo and status at 344px, and each is one line high (18 to 20px).
- **Focus after a keyboard archive (round 1 REASONED, left open).** Focus is still `BODY` after Enter archives a card. The spec sets no focus target, so this stays the owner's call and does not block.
- **Builder suite.** I subclassed the builder's test class, so all 13 builder tests ran again with my tests, and all of them pass.

## Where I ran
- Worktree: .worktrees/159-DSB-11-archive-and-unarchive-adversarial (at 43830bf, now removed)
- Ran: `python3 -m unittest tests.test_adv_archive -v` → this ran my 4 tests plus the builder's 13 inherited ones, and the inherited ones all pass. Of my 4, `test_old_error_is_cleared_when_the_next_request_starts` passes (round 1's proved finding is fixed). `test_board_and_archive_at_360px_have_no_horizontal_scroll` passes (sw 360 <= iw 360 on both views). `test_focus_after_keyboard_archive` prints `FOCUS BODY#` (an observation, no assertion). `test_overlapping_requests_slow_failure_then_fast_success` failed on its first run because of a mistake in my test: the stub `job` exits 0 without writing `archived`, so the card never left the board.
- Ran: `python3 -m unittest tests.test_adv_archive.Adv.test_overlapping_requests_slow_failure_then_fast_success tests.test_adv_archive.Adv.test_old_error_is_cleared_when_the_next_request_starts -v` → OK. I changed the overlap test to sleep 5 s instead of waiting for the card to leave. The status then showed `{'cls': 'status error', 'text': 'slow refusal', 'bold': 0}`.
- No test: factory/dashboard.html → unchanged since round 1, and the header-link tests exercise it.
- No test: factory/dashboard/drawer.js → unchanged since round 1, and the builder's no-drawer tests exercise it.
- No test: docs/dashboard/DEVLOG.md, docs/dashboard/PLAN.md, README.md → prose, no behaviour.
