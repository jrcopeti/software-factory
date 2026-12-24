VERDICT: PASS

## Summary
- Reviewed 68155827b11af13b92b475dcb312a88098bbe335
- Static pass: round 2's new tests reach the paths round 1 found untested: an unknown stored value, blocked storage (both the read and the write), every token value checked against DESIGN.md, the scrim colour, the focus ring, and the new `pageshow` restore. I found no gap rated 8 or higher.
- I replanted all 5 survivors from round 1 and all 5 are now killed. I ran 6 new mutants on lines changed since dfdb554 (the `pageshow` handler, the moved `choose()` line, and the widened colour-scan regex). All 6 were killed. 11 mutants in total, 0 survived.
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- factory/dashboard/theme.js:10 (replant R1): `value === 'light' || value === 'dark' ? value : null` → `value`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (test_a_stored_value_that_is_not_light_or_dark_is_ignored)
- factory/dashboard/theme.js:12 (replant R2): catch `return null` → `return 'dark'`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (test_blocked_storage_follows_the_system_and_the_toggle_still_switches)
- factory/dashboard/dashboard.css:38 (replant R3): light `--panel: #f0eee8;` → `--panel: #f0eee9;`. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme`. killed (test_every_colour_token_has_its_design_value, light --panel)
- factory/dashboard/dashboard.css:246 (replant R4): `.scrim background: var(--scrim);` → `var(--bg);`. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme`. killed (test_the_scrim_takes_each_theme_s_scrim_colour)
- factory/dashboard/dashboard.css:108 (replant R5): `.theme-toggle:focus-visible { outline: 2px solid var(--active);` → `outline: none;`. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme`. killed (test_keyboard_focus_on_the_toggle_shows_the_active_ring)
- factory/dashboard/theme.js:34: `if (event.persisted) {` → `if (false) {`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (test_back_to_the_board_shows_the_choice_stored_on_the_archive)
- factory/dashboard/theme.js:34: `if (event.persisted) {` → `if (!event.persisted) {`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (test_back_to_the_board_shows_the_choice_stored_on_the_archive)
- factory/dashboard/theme.js:35: dropped `choose()` in the pageshow handler. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (test_back_to_the_board_shows_the_choice_stored_on_the_archive)
- factory/dashboard/theme.js:36: dropped `name(button)` in the pageshow handler. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (test_back_to_the_board_shows_the_choice_stored_on_the_archive)
- factory/dashboard/theme.js:24: `.matches ? 'light' : 'dark'` → `.matches ? 'light' : 'light'` in `choose()`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (4 failures)
- tests/test_dashboard.py:375: colour-scan regex `[{};]` → `[{;]`. Tests: `python3 -m unittest tests.test_dashboard`. killed (test_the_colour_scan_reports_a_literal_added_to_a_rule, nested case)

## Judged claims
None. build.md has no `## Equivalent claims` section.

## Notes
- Rating 4: the Back test needs headless Chrome to restore the board from the back/forward cache. N1 shows that it does today. If a later Chrome or agent-browser setting turns that cache off, the page would reload, run the script fresh and pass the test without ever reaching the `pageshow` path. Nothing asserts that the restore came from the cache (for example, a `persisted` flag recorded on the page).
- Rating 3: no test opens a second tab. The spec rules out live following, so this is out of scope.
- Brittle: `test_every_colour_token_has_its_design_value` parses CSS with `(--[\w-]+): ([^;]+);` and DESIGN.md with an exact table-row shape. Reformatting either file without changing a colour (extra spaces before the colon, or a reflowed table) would break the test. The `TOKENS` indent dependence from round 1 still applies.

## Where I ran
- Worktree: .worktrees/160-DSB-13-light-mode-mutant
- Ran: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme` on the unmutated tree at 6815582 → 48 tests OK
- Ran: 5 replants of round 1's survivors and 6 new mutants, one at a time, through a script in the scratch git folder. The script restored each file and confirmed `git status --porcelain` was empty after each one → 11 killed, 0 survived
- No mutant: factory/dashboard/dashboard.css (new lines) → no line in it changed since dfdb554. The only CSS mutants this round are the replants.
- No mutant: tests/test_dashboard_browser_theme.py → test code. The mutants went into theme.js and dashboard.css, which it exercises.
- No mutant: docs/dashboard/PLAN.md, docs/dashboard/DEVLOG.md → Markdown, static pass only
