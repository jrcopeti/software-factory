STATUS: READY

# Build: Archive and unarchive on the dashboard page

## Summary
- Done cards on the board have an icon button named `Archive <id>`. `/archived-jobs` shows one Archived grid of the same cards, each with `ended <date>` and an `Unarchive <id>` button. The header link reads `Archive (<n>)` or `Board`, and the footer counts the view on screen.
- A failed request shows its escaped message on the status line. The next request clears it as soon as it starts (round 2).
- On a phone, the header's link, repo and status wrap as whole items (round 2).
- Round 3 changes tests only. Three new tests kill the round-2 mutant review's survivors: both board problems on the status line, the header at 360px and 390px, and the header link beside a long repo name at 800px. The archive browser test file now has 16 tests. Draft PR #482.

## Changes
- `factory/dashboard/main.js`: `act()` now resets the status line to `<kind> <id>…` (neutral style, escaped) when it starts, so an earlier error goes away at once. The problems branch of `poll()` uses `showError` (same escaped output). Unchanged from round 1: `ARCHIVE` view switch, `viewLink`, `actError` kept on the status line through polls, and one click listener for the buttons.
- `factory/dashboard/board.js`: `actButton` builds `data-act` and the label from one `verb`. Unchanged from round 1: the inline SVG icon, `card(job, archive)` with the end date in the archive only, and `render(board, archive)` with the Archived section.
- `factory/dashboard/dashboard.css`: `.view-link` gets `white-space: nowrap`. At max-width 640px, `header .meta` gets `flex-wrap: wrap; justify-content: flex-end`.
- `factory/dashboard/drawer.js`, `factory/dashboard.html`: unchanged since round 1 (the listeners skip buttons inside a card, and `#view-link` sits in the header).
- `tests/test_dashboard_browser_archive.py`: adds the `HOLD_POLL` and `STUB_POST` page helpers, a board-view "no `.ended`" check in the buttons test, and four tests:
  - a failure shows at once and the next request clears it (with polls held);
  - after a failure, a success brings the normal line back;
  - a body with no `error` shows `HTTP 502`, and a network failure shows `Failed to fetch`;
  - the archive lists newest `ended` first, and a job with no end date shows none.
- Round 3, `tests/test_dashboard_browser_archive.py`: adds `HEADER`, which counts each header item's text lines with a Range so a stretched flex item can't hide a wrap. Adds three tests: `test_the_status_line_names_every_board_problem` (two broken `job.json`, status text equals `board()`'s problems joined by ` · `), `test_the_header_items_stay_on_one_line_each_on_a_phone` (360px and 390px, no sideways scroll) and `test_the_header_link_stays_on_one_line_beside_a_long_repo_name` (temp repo `config.json` name made long, 800px).
- `docs/dashboard/DEVLOG.md`: one review line added to the step 11 entry. `docs/dashboard/PLAN.md`: unchanged since round 1.

## Acceptance criteria
1. [x] [build] Archive by click, leave the board, `archived` in job.json, show at `/archived-jobs`, unarchive back into Done with `archived` gone: `test_a_card_archived_from_the_board_unarchives_from_the_archive_back_into_done` passes this round.
2. [x] [build] Only `010-merged` and `011-rejected` have `Archive <id>` buttons, and every other card has none: `test_only_done_cards_have_an_archive_button_and_archive_cards_only_an_unarchive_one` passes. It collects all 11 cards and now also checks that no board card has an end date.
3. [x] [build] The board footer cost drops by exactly $5.00 and the archive footer shows `$5.00`: `test_the_board_total_drops_by_the_archived_cost_and_the_archive_counts_only_its_jobs` passes.
4. [x] [build] Enter on a focused `Archive` button archives, Space on a focused `Unarchive` button unarchives, and the drawer stays closed: `test_enter_archives_and_space_unarchives_and_neither_opens_the_drawer` passes.
5. [x] [build] A button click opens no drawer and a title click does, in both views: `test_a_button_click_opens_no_drawer_and_a_title_click_does_in_both_views` passes.
6. [x] [build] The 409 message shows escaped and stays through polls, and the card stays: `test_a_failed_request_shows_its_escaped_message_through_later_polls` passes this round (`status error`, text contains `<b>nope</b>`, no `b` element, unchanged after 4.5 s). The clearing and fallback tests pass too.
7. [x] [build] The header link reads `Archive (0)`, then `Archive (1)` and leads to `/archived-jobs` with no target. There it reads `Board` and leads to `/dashboard.html`: `test_the_header_links_the_board_and_the_archive_with_the_archived_count` passes.
8. [x] [build] At 360px the cards sit one per row and fit, with no sideways scroll. At 1280px they share a row: `test_the_archive_shows_one_card_per_row_at_360px_and_more_at_1280px` passes. `test_the_header_items_stay_on_one_line_each_on_a_phone` passes at 360px and 390px.
9. [x] [build] Archived cards show `ended <date>`, and a click opens the drawer with `Fixture job rejected` in `#d-title`: `test_the_archive_is_one_section_of_cards_with_their_end_date_and_the_drawer_opens_there` passes.
10. [x] [build] The existing tests still pass: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser tests.test_dashboard_browser_board tests.test_dashboard_browser_drawer tests.test_dashboard_browser_archive tests.test_repo_layout` ran 93 tests, OK, this round.
11. [x] [build] Plan row and devlog: `grep -n "^| DSB | 11 " docs/dashboard/PLAN.md` ends in `| done 2026-12-22 (#482) |`. `tail -n 30 docs/dashboard/DEVLOG.md` shows the step 11 entry, dated 2026-12-22, with its review line.

## Validation
- `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser tests.test_dashboard_browser_board tests.test_dashboard_browser_drawer tests.test_dashboard_browser_archive tests.test_repo_layout`: 93 tests, OK (round 3).
- Round 3 mutant replay, with a scratch script that applies one mutant, runs the named test, then restores the file. All 3 were killed:
  - `main.js` `problems.join(' · ')` → `problems[0]`
  - `dashboard.css` `.view-link` without `white-space: nowrap`
  - `dashboard.css` without `header .meta { flex-wrap: wrap; … }`
- In round 2 the same replay killed all 7 earlier mutants.
- The new header tests failed on the unmutated code when they measured box height, because flex stretch makes the link as tall as the repo. I switched them to counting text lines with a Range, and they pass on the real code.
- The pre-commit hook (gitleaks) passed on every commit.

## Log
### Round 1
- Built the buttons, the archive view, the header link, the status-line rule and the no-drawer rule. Added the browser tests. Marked the plan row, appended the devlog entry and opened draft PR #482.
- Reworded the test commit from `test(...)` to `feat(...)` before opening the PR, so every commit type matches the branch.
- Passed three README facts to the prose-writer with `job brief-add`.

### Round 2
- adversarial 1 [PROVED], the old error is not cleared when the next request starts: fixed. `act()` resets the status line when it starts. Killing test: `test_a_failure_shows_at_once_and_the_next_request_clears_it_when_it_starts`, with polls held so only the request can change the line.
- adversarial 2 [REASONED], focus falls to `<body>` after a keyboard archive: not changed. The spec and criteria set no focus target, and the reviewer leaves the choice to the owner. A follow-up could move focus to the next card or to the column.
- mutant 1, `actError = null` dropped: killed by `test_a_success_after_a_failure_puts_the_normal_line_back_on_the_next_poll`.
- mutant 2, `HTTP` fallback: killed by `test_an_answer_with_no_error_shows_its_http_status_and_a_network_failure_its_message`. The test also covers the network-error branch from the mutant notes.
- mutant 3, end date on board cards: killed by the new no-`.ended` check in the buttons test.
- mutant 4 (end date with no `ended`) and mutant 5 (archive order): killed by `test_the_archive_lists_newest_ended_first_and_a_job_with_no_end_shows_no_date`.
- mutant 6, the error shown only at the next poll: killed by the held-poll test above.
- ui 1, header items wrap mid-text on a phone: fixed with `white-space: nowrap` on `.view-link` and a wrapping `header .meta` under 640px. Checked at 390px.
- code review judgement calls (both optional, both done): the problems branch now uses `showError`, and `actButton` builds the action and the label from one verb.
- Optional notes I did not act on: the fixed 4.5 s sleep, a pending state on the button, `aria-live` on the status line, a separate page title and `align-items: start` on the grid. None is in the spec. The status line now shows `<kind> <id>…` while a request runs, which partly covers the pending state.
- Passed one more README fact to the prose-writer (the line shown while a request runs) and added one review line to the devlog entry.

### Round 3
- mutant 1 [SURVIVED], only the first board problem on the status line: killed by `test_the_status_line_names_every_board_problem`.
- mutant 2 [SURVIVED], `.view-link` without `white-space: nowrap`: killed by `test_the_header_link_stays_on_one_line_beside_a_long_repo_name`. At phone widths the wrapping rule alone keeps the link whole, so the case that needs `nowrap` is above 640px with a long repo name, where the meta row does not wrap.
- mutant 3 [SURVIVED], the phone `header .meta` wrap removed: killed by `test_the_header_items_stay_on_one_line_each_on_a_phone`.
- Mutant notes not acted on: `esc` in the pending line (job ids are slugs), a request error together with board problems, and the fixed sleeps tied to `POLL_MS`. None is a finding. No source change this round, so the devlog is unchanged.
