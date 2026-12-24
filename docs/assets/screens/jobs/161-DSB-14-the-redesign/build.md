STATUS: READY

# Build: Dashboard redesign: layout and parts from DESIGN.md and the mockup

## Summary
- The board, cards, chips, drawer and archive now follow DESIGN.md and the mockup in both themes. Columns are trays at least 376px wide, the four waiting and running states have gradient borders, flags and PR status chips are pills, and the three icon buttons share one round style.
- The top bar shows the logo, version and repo name, then a Board / Archive switch (`#view-board`, `#view-archive` with the archived count), then the totals, the status line and the toggle. In the archive the totals read `<n> archived`.
- DM Sans is bundled in `factory/dashboard/` and listed in `manifest.json`, so the page loads nothing from another origin, and no text is under 11px. The card the drawer shows gets the class `open`, and the drawer's 2px top line takes that card's gradient.
- Round 2: a long total now wraps on a phone, so the page never scrolls sideways (adversarial finding). New tests kill the four surviving mutants: the Merged chip tone, each drawer state and its clearing, and the card transition under reduced motion.
- Draft PR #487 is open. PLAN row 14 is marked done and the DEVLOG has its entry. Retaking the screenshot is left to the owner.

## Changes
- `factory/dashboard/dm-sans-latin.woff2`, `factory/dashboard/dm-sans-OFL.txt`: byte-for-byte copies of `docs/dashboard/fonts/`. `manifest.json` lists both.
- `factory/dashboard/dashboard.css`: the two colour blocks are unchanged. A third `:root` block holds the type, spacing and shape tokens, followed by one `@font-face`. Everything below that was rewritten from DESIGN.md and the mockup: the top bar and view switch, `.icon-btn` (32px, 28px on a card, 44px at 640px or less), trays and pill counts with the arrows gone, the card base and the gradient state borders made with padding-box and border-box backgrounds, the glows, the done card (no opacity, muted title) and the rejected card (muted, struck through), `.card.open`, the flags, the chips (6px radius, 11px, 3px apart, 40px round label, lowercase resolver chip), the PR status pill (with `merged`), the 2px drawer state line and its wash, the file-row tone shapes, the `--btn` open file, the 354px archive grid, and the square error dot. Reduced motion also turns off the card transition. All text sizes now come from tokens.
- `factory/dashboard.html`: the header is now `.brand` (logo, `#version`, `#repo`), `nav.views` (two static links), then `.bar-end` (`#totals`, `#status`, `#theme-toggle.icon-btn`). `#view-link` is removed and `#totals` moved out of the footer. The close button is an `icon-btn` with the close SVG and `title="Close"`.
- `factory/dashboard/main.js`: `viewSwitch()` sets the archived count and `aria-current="page"` on each poll. It replaces `viewLink()`.
- `factory/dashboard/board.js`: the pulse dot gets `role="img"`, the card button gets `icon-btn` and the mockup's archive and unarchive icons, `prStatusChip` adds `merged` for Merged, and the archive's totals start with `<n> archived`.
- `factory/dashboard/drawer.js`: `markOpen()` puts `open` on the drawer's card and sets `data-state` on `.drawer` (live, approved, needs-human or needs-info). It runs on each refresh, so the class survives redraws, and again on close, which removes the class.
- `tests/test_dashboard.py`: the column test is renamed to `..._keep_376px_...` and pins 376px. The phone test checks for no 376px and no `content: "›"`. The round label is pinned at `width: 40px; flex: none;`. New `DashboardTypeTest`: no text size in px under 11 (font-size, font shorthand and `--text-*`), with a self-check on 10px, 10.5px and a 9px token, plus exactly one `@font-face` that names `dm-sans-latin.woff2` and no `http`.
- `tests/test_dashboard_browser.py`: the seven-reviewer test runs under `set media dark` and `set media light` and checks the theme each time.
- `tests/test_dashboard_browser_board.py`: four new tests. One checks the six states' markers in both themes, one the font and same-origin resources, one the icon buttons, and one the open card (it survives a redraw and goes on Escape).
- `tests/test_dashboard_browser_archive.py`: the view-switch test replaces the header-link test, the archive totals read `1 archived`, and the phone and long-repo tests measure `views`, `repo`, `totals` and `status` by their text nodes.
- `tests/test_dashboard_browser_theme.py`: `VIEW` now reads the switch link marked current, and the Back test clicks `#view-archive`.
- Round 2, `factory/dashboard/dashboard.css`: at 640px or less, `.totals { white-space: normal; }`, so a long total wraps at its spaces.
- Round 2, tests:
  - `tests/test_dashboard_browser_archive.py::test_a_long_archive_total_does_not_scroll_the_phone_page_sideways` (30 archived jobs, 360px and 390px).
  - `tests/test_dashboard_browser.py::test_a_merged_pr_chip_takes_the_merged_tone_and_an_open_one_the_plain_look` (card and drawer, colour checked against `--merged` and `--muted`).
  - `tests/test_dashboard_browser_board.py::test_the_drawer_takes_the_state_of_each_card_it_opens_and_none_from_a_card_without_one` (live, needs-human, needs-info and approved, then a merged card: no `data-state` and the `::before` line is `none`).
  - `tests/test_dashboard.py::test_reduced_motion_stops_the_card_transition`.
- `docs/dashboard/DESIGN.md`: the Top bar bullet now says the repo name stays after the version, the links are `#view-board` and `#view-archive`, and the archive's totals read `<n> archived`.
- `docs/dashboard/PLAN.md`: row 14 is `done 2026-12-23 (#487)`. `docs/dashboard/DEVLOG.md`: a new entry, "Step 14, the redesign (#487)".

## Acceptance criteria
1. [x] [build] The font files are bundled and installed: both `cmp` commands exit 0, `grep -c 'factory/dashboard/dm-sans' manifest.json` prints 2, and `python3 -m unittest tests.test_dashboard -k installed` passes.
2. [x] [build] The stylesheet loads DM Sans with one local `@font-face`, and the page fetches nothing from another origin: `grep -c '@font-face'` prints 1, and `test_the_bundled_font_loads_and_every_resource_comes_from_the_page_s_own_server` passes. In that test `document.fonts.check` is true, `/dashboard/dm-sans-latin.woff2` is among the resources, and every resource has the page's origin.
3. [x] [build] No text under 11px, and the check catches 10px: `tests.test_dashboard` passes (40+3 tests, `DashboardTypeTest` included), and the `grep -nE 'font-size: ?(10(\.5)?|[0-9])px'` prints nothing.
4. [x] [build] The colour blocks are unchanged, the new tokens are defined and there is no literal colour: `-k colour` and `-k token` pass, and the `--radius-panel: 18px` and `--text-xs: 11px` greps each print one line (84, 70).
5. [x] [build] Columns are at least 376px and scroll sideways, with no arrows: `-k Column` passes and `grep -c '360px'` prints 0.
6. [x] [build] The phone layout is one column with no sideways scroll and header items that wrap whole: `tests.test_dashboard -k phone` passes, and `tests.test_dashboard_browser_archive -k phone` passes at 360px and 390px (3 tests in round 2, the long-total case included).
7. [x] [build] Chip rows keep their rules: `-k chips` passes, and the `width: 40px; flex: none;` grep prints line 254.
8. [x] [build] Eight chips fit one line with 16px spare in dark and light: `test_seven_reviewers_fit_one_line_at_the_minimum_column_width_in_both_themes` passes, with a subtest for each theme that checks `data-theme`.
9. [x] [build] Motion stops under reduced motion: `-k reduced` and `-k pulsing` pass.
10. [x] [build] Every fixture card state can be told apart without colour in both themes, and the done card has opacity 1: `test_each_card_state_has_markers_of_its_own_in_both_themes` passes. It finds the `img`/`running` pulse, MERGE IT + hint, your call + hint, asked author, `Archive 010-merged` with opacity `1`, and rejected with `line-through`, and the six marker sets are all different.
11. [x] [build] Icon buttons hold an SVG and are named by their title, and the close button has no `×`: `test_every_icon_button_holds_an_svg_and_is_named_by_its_title` passes, and `grep -c '×' factory/dashboard.html` prints 0.
12. [x] [build] The card the drawer shows has `open` and loses it on close: `test_the_card_the_drawer_shows_is_open_until_the_drawer_closes` passes. It also checks that `data-state` is `approved` and that the class survives a redraw caused by a new job.
13. [x] [build] The view switch links both views, shows the count and marks the current view, and the archive totals read `<n> archived`: `tests.test_dashboard_browser_archive` passes (17 tests), and `grep -c 'view-link'` prints 0 for `factory/dashboard.html` and `factory/dashboard/main.js`.
14. [x] [build] The theme tests pass with the new switch: `tests.test_dashboard_browser_theme` passes.
15. [x] [build] The drawer, archive and board browser tests pass, and the PR status chip is the same on the card and in the drawer: `tests.test_dashboard_browser tests.test_dashboard_browser_drawer tests.test_dashboard_browser_archive tests.test_dashboard_browser_board` all pass, including `test_the_card_and_the_drawer_show_the_same_pr_status_chip` and, new in round 2, the Merged chip check on both the card and the drawer.
16. [x] [build] The fixture board looks like the mockup in both themes. In round 2 the only visual change was phone-only totals wrapping, and the UI and UX reviews (PASS) found the board, drawer and archive matching the mockup in both themes. Round 1 evidence: I served it with the `factory/project.md` recipe and opened it with agent-browser at 1280x800. In dark, the board's trays, pill counts, gradient live and asked-author cards, the glowing Owner cards (your call, MERGE IT), the 40px round labels, the pill switch and the totals on the right all match the mockup's dark board. In light, the drawer for `008-approved` shows the green state line and wash, the `--btn` pill on the open file, dot and diamond file shapes and the round close icon. `/archived-jobs` after archiving `010-merged` shows one Archived tray, `Archive 1` marked current, `1 archived · $5.00 API-equivalent · 1.2M tok` and the unarchive icon. At 360px it is one column, the totals sit under the switch, and scrollWidth is 360.
17. [x] [build] The step is closed in the plan, logged, and DESIGN.md matches: the PLAN row ends in `| done 2026-12-23 (#487) |`, the last DEVLOG heading is `## 2026-12-23: Step 14, the redesign (#487)`, and `grep -n archived docs/dashboard/DESIGN.md` shows the top bar's `<n> archived` totals (line 153).

## Validation
- Round 2: `python3 -m unittest` on the eight dashboard test modules: 221 tests, OK. Each new test was run against its mutant (Merged tone removed, `delete dataset.state` removed, `STATES = ['approved']`, card transition rule removed) and against the reverted totals rule, and each one failed.
- `python3 -m unittest tests.test_dashboard tests.test_dashboard_board tests.test_dashboard_server tests.test_dashboard_browser tests.test_dashboard_browser_drawer tests.test_dashboard_browser_archive tests.test_dashboard_browser_theme tests.test_dashboard_browser_board`: 217 tests, OK.
- `python3 -m unittest tests.test_config_literals tests.test_repo_layout tests.test_installer tests.test_install_sh`: 96 tests, OK.
- `python3 -m unittest tests.test_skill_plan_epic tests.test_skill_add_step`: 90 tests, OK.
- The acceptance-criteria greps and `cmp` commands above all passed.
- The pre-commit hook (gitleaks and the other checks) passed on every commit.
- The full `bash factory/checks.sh` was not run here. The gate runs it.

## Log
### Round 1
- Built the step from the spec. Choices within the spec:
  - The header's right group is `.bar-end`, not `.meta`, so the card's `.meta` rule no longer styles the header.
  - Conflict keeps the `bad` class (the existing browser test pins `chip pr-status bad`), and `.chip.pr-status.bad` gives it the tint with no border.
  - The empty pill count is hidden (`.count:empty`), and the archive tray's heading is `--merged`.
  - The drawer state is a `data-state` attribute set from the open card's classes.
- The first browser run failed the header one-line check. The switch's count is set in another font, and the range's element boxes have a different top. The test now reads the text nodes' boxes, accepts tops within 8px, and still fails when the switch wraps (checked by forcing a wrap).
- Passed three README facts to the prose-writer with `job brief-add`: the count shows 0, the licence file, and the two totals formats.
- Opened draft PR #487. Commits: the font bundle, the redesign with its tests, the DESIGN.md top bar, and then PLAN and DEVLOG as the last commit.

### Round 2
- Adversarial 1 [PROVED], a long total scrolled the phone page sideways: on a phone `.totals` now wraps (`white-space: normal`). Its proving case is in the archive browser tests, and it fails without the fix.
- Mutant 1, the Merged tone: new browser test checks `chip pr-status merged` in `--merged` on the card and in the drawer, and an Open chip in `--muted`.
- Mutant 2, the drawer state left in place: the new drawer-state test opens 008-approved, then 010-merged, and expects no `data-state` and no gradient line.
- Mutant 3, `STATES` cut down: the same test checks live, needs-human, needs-info and approved, each with a gradient line.
- Mutant 4, the reduced-motion card transition: new source test pins `.card { transition: none; }` inside the reduced-motion rule.
- Code 1 and spec 1 [prose], README "under the logo": I left README.md alone. I passed the fix to the prose-writer with `job brief-add`, plus the shaped file-tone fact and the phone totals-wrap fact.
- Code judgement call (the `STATES` list repeated in CSS): kept as it is. The review says it is acceptable for this step.
- Notes: `aria-current` before the first poll (UX) and the stretched wrapped chip at 360px (UI) are optional PASS notes, outside the spec. No change.
- The DEVLOG entry gained a "Review, round 1" line, because the totals wrap changed what was built.
