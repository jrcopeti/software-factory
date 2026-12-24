STATUS: READY

# Build: Light mode for the dashboard

## Summary
- `dashboard.css` opens with two token blocks, `:root` (dark, the default) and `:root[data-theme="light"]`, each with all 30 colour variables of DESIGN.md plus `color-scheme`; the scrim uses `var(--scrim)`.
- Classic script `factory/dashboard/theme.js` in `<head>` sets `data-theme` before paint (stored choice under `factory-theme`, else the system setting) and drives the header toggle. In round 2 it also re-applies the stored choice on a page restored by Back.
- Header toggle `#theme-toggle` (moon/sun inline SVG, named "Switch to light theme" / "Switch to dark theme") is on the board and the archive. In light, the logo is inverted and multiplied.
- Round 2 added tests: every token value against DESIGN.md, a nested-rule case for the colour scan, and browser cases for an unknown stored value, blocked storage, Back, the scrim and the focus ring. PLAN and DEVLOG now cite PR #486.

## Changes
- `factory/dashboard/dashboard.css`: dark and light token blocks (`--mono` in `:root` only); `.scrim` uses `var(--scrim)`; `:root[data-theme="light"] .logo` takes `filter: invert(1)` and `mix-blend-mode: multiply`; `.theme-toggle` copies `.close` (32px, `--line` border, `--muted`, hover `--text`/`--muted` border, 2px `--active` focus outline with a 2px offset), styles its SVG, and shows the moon in dark and the sun in light; `header .meta { align-items: center; }`.
- `factory/dashboard/theme.js`: reads `localStorage` (only `light`/`dark` count, and a throw falls back to the system), else `matchMedia('(prefers-color-scheme: light)')`, and sets `data-theme` on `<html>`. On DOMContentLoaded it names the toggle and binds the click (flip, rename, store; a blocked store is caught). Round 2: a `pageshow` handler runs the same choice and naming again when `event.persisted`.
- `factory/dashboard.html`: the classic script tag after the stylesheet link, and the toggle with both `aria-hidden` SVGs after `#status`.
- `manifest.json`, `tests/dashboard_page.py`: `theme.js` listed; the docstring says seven files.
- `tests/test_dashboard.py`: `DashboardThemeTest` covers the token blocks, the colour scan (round 2: it also reads declarations after `}`), the self-check (`#fff`, `White`, and round 2's nested `#abc`), round 2's `test_every_colour_token_has_its_design_value` (parses both DESIGN.md tables and compares all 30 values per block), and the head script.
- `tests/test_dashboard_browser_theme.py`: cases (a) to (f). Round 2 added an unknown stored value, blocked storage via an `--init-script` (system followed, toggle works, `errors` empty), Back from the archive, the scrim colour in both themes, and the toggle's focus ring.
- `docs/dashboard/PLAN.md`: step 13 Status `done 2026-12-23 (#486)`.
- `docs/dashboard/DEVLOG.md`: last entry `## 2026-12-23: Step 13, light mode (#486)`, with a round 2 bullet on the review fixes.

## Acceptance criteria
1. [x] [build] `dashboard.css` opens with a `:root` block and a `:root[data-theme="light"]` block. Each defines all 30 colour variables from both DESIGN.md tables with the exact values, plus `color-scheme`: `python3 -m unittest tests.test_dashboard -k token` OK (now also compares every value with DESIGN.md); `grep -c` for `--scrim:`, `--glow:`, `--btn-text:` and `--grad-info-3:` each prints `2`.
2. [x] [build] No literal colour appears below the token blocks, and `.scrim` uses `var(--scrim)`: `python3 -m unittest tests.test_dashboard` OK; `grep -n 'rgba(5, 6, 10'` prints nothing; the scrim browser test reads `rgba(0, 0, 0, 0.6)` in dark and `rgba(22, 21, 15, 0.35)` in light.
3. [x] [build] The colour scan fails when `color: #fff;` is added to a rule: the self-check test passes. Manual check in round 1: an appended `.card { color: #fff; }` failed `tests.test_dashboard` with `[] != ['#fff']`, then I reverted the line. The scan logic was only widened since, and the self-check still asserts `['#fff']`.
4. [x] [build] `dashboard.html` loads `dashboard/theme.js` in `<head>` as a classic script and has no inline script body. `theme.js` is in `manifest.json`: `tests.test_dashboard` OK, including `DashboardModulesTest`; `grep -n theme.js` shows `factory/dashboard.html:8` and `manifest.json:36`.
5. [x] [build] Light system setting with nothing stored gives `rgb(232, 230, 223)`: `python3 -m unittest tests.test_dashboard_browser_theme` OK, 11 tests (case a).
6. [x] [build] Dark system setting gives `rgb(20, 20, 20)` and "Switch to light theme": same run OK (case b).
7. [x] [build] From light, one click and a reload leave the page dark: same run OK (case c).
8. [x] [build] The toggle works from the keyboard, and a stored choice beats the system setting after a reload: same run OK (case d).
9. [x] [build] The logo is `invert(1)`/`multiply` in light and `none`/`lighten` in dark: same run OK (case e).
10. [x] [build] `/archived-jobs` shows the toggle and the stored theme: same run OK (case f).
11. [x] [build] The phone header still holds each item on one line: `python3 -m unittest tests.test_dashboard_browser_archive` OK, including `test_the_header_items_stay_on_one_line_each_on_a_phone`.
12. [x] [build] The step is closed in the plan and logged: the `| DSB | 13 |` row ends in `| done 2026-12-23 (#486) |`, and `## 2026-12-23: Step 13, light mode (#486)` is the last `## ` heading of `docs/dashboard/DEVLOG.md`. The spec wrote `(#436)` because the PR number was unknown, and its Assumptions say the approver may ask for the PR number. Round 2's code review asked for it, per `factory/conventions.md`.

## Validation
- `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme tests.test_dashboard_browser_archive tests.test_repo_layout`: passed (71 tests) on the final tree.
- Mutant re-runs (restored afterwards; `git status` clean). The old `theme.js` with finding 1's or finding 2's mutant fails the unknown-value, blocked-storage and Back tests. The CSS with `--panel: #f0eee9`, `.scrim` on `var(--bg)` and the focus outline `none` fails the design-value, scrim and focus-ring tests.

## Log
### Round 1
- Built the token blocks, `theme.js`, the toggle, the logo rule, the manifest and helper entries, and the source and browser tests. Marked the PLAN row done and appended the DEVLOG entry.
- Design choice: the HTML holds both icons, and CSS shows one per `data-theme`, so the icon is right before any script runs after the body. `theme.js` sets the name on DOMContentLoaded and on each click. The `localStorage` key is `factory-theme`.
- After the visual check I added `header .meta { align-items: center; }`, because the text sat at the top of the 32px button's row. The phone header test still passes.
- README is prose-owned: I passed three facts with `job brief-add` (where the button sits and its icons, blocked storage, the system setting read at load).
- Commits `feat(dashboard): add a light theme with a remembered header toggle` and `docs(dashboard): mark step 13 done and log light mode`. Pushed, and opened draft PR #486.
- Fix pass 1: the gate failed on `test_the_header_items_stay_on_one_line_each_on_a_phone` (width 360) at commit dfdb554, before any assertion ran. `agent-browser set viewport` reported "Auto-launch failed: Timed out after 30000ms waiting for Chrome to start", so Chrome failed to start under the gate's 8-worker load. Re-running `python3 -m unittest tests.test_dashboard_browser_archive -k phone` on dfdb554 passed (1 test, OK). I judge it flaky, so there is no new commit and the gate re-runs the same commit.

### Round 2
- adversarial 1 [REASONED] (Back shows the old theme): `theme.js` now re-runs the choice and the naming on `pageshow` when `event.persisted`. New browser test `test_back_to_the_board_shows_the_choice_stored_on_the_archive` fails on the round 1 script and passes now. I did not add a `storage` listener for a second open tab: the spec reads the choice at load and rules out live following.
- adversarial 2 [PROVED] (scan misses a declaration after a nested rule): the scan now also reads a declaration after `}`, and the self-check asserts `['#abc']` for `.x { &:hover { opacity: 1; } color: #abc; }`.
- adversarial, not caused by this change (header and card share `.meta`): no change; it is step 14's to split.
- code 1 (PLAN and DEVLOG cite the issue, not the PR): both now cite #486. I also fixed the double blank line before the DEVLOG entry (code note).
- code judgement call (the duplicated browser harness): no change; the spec asked for the copy.
- mutant 1 [SURVIVED] (unknown stored value): `test_a_stored_value_that_is_not_light_or_dark_is_ignored` (stores `blue`, light system, expects the light background and "Switch to dark theme").
- mutant 2 [SURVIVED] (blocked storage): `test_blocked_storage_follows_the_system_and_the_toggle_still_switches` (an init script makes `localStorage` throw; expects light, then dark after a click, and an empty `agent-browser errors`). It also covers the `setItem` catch from the notes.
- mutant 3 [SURVIVED] (token values beyond `--bg`): `test_every_colour_token_has_its_design_value`.
- mutant 4 [SURVIVED] (scrim): `test_the_scrim_takes_each_theme_s_scrim_colour`.
- mutant 5 [SURVIVED] (focus ring): `test_keyboard_focus_on_the_toggle_shows_the_active_ring` (`:focus-visible` true, outline `solid 2px rgb(116, 180, 255)`, offset `2px`).
- Commits `fix(dashboard): apply the stored theme on a page restored by Back` and `docs(dashboard): cite PR #486 for step 13 and log the review fixes`, pushed. The first one's `fix` type doesn't match the `feat` branch type that `factory/conventions.md` asks for. I left it rather than force-push a rewritten history.
