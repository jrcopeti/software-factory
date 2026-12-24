# Light mode for the dashboard

> Issue #436: DSB-13-Light mode

## Summary
- Builds step DSB-13 of `docs/dashboard/PLAN.md` as intake scoped it: both colour token sets from `docs/dashboard/DESIGN.md`, following the system setting, a remembered header toggle, the light logo rule, and tests.
- The plan's goal says `factory/dashboard.html` must hold no inline `<script>` body, so the "no flash" part uses a new classic script, `factory/dashboard/theme.js`, loaded in `<head>`. It sets `data-theme` on `<html>` before the body paints.
- So the CSS has exactly two token blocks, `:root` (dark, the default) and `:root[data-theme="light"]`. The scrim's `rgba(...)` moves into `--scrim`, and a new source test fails on any colour literal outside those two blocks.
- New browser tests in `tests/test_dashboard_browser_theme.py`. `README.md` gets the light mode paragraph through the Docs brief, and the plan row and devlog entry close the step.

## Context
- **Stylesheet:** `factory/dashboard/dashboard.css` opens with one `:root` block of 14 colour variables plus `--mono`, using the old values (`--bg: #14151b` and so on). Every rule below it uses `var(...)` or `color-mix(in srgb, var(--x) N%, transparent)`. The one literal colour is `.scrim { background: rgba(5, 6, 10, .55); }`. The comment above `.logo` says the logo is "white on black", so a scan for colour names has to strip comments first. `.logo` has `mix-blend-mode: lighten`.
- **Design source:** `docs/dashboard/DESIGN.md` has two tables under "Colour tokens". The first holds the 14 existing variables with dark and light values. The second, "New variables", holds `--btn`, `--btn-text`, `--scrim`, `--glow` and the twelve `--grad-*` hues. The "Logo" section gives the light rule (`filter: invert(1)` with `mix-blend-mode: multiply`). The "Icon button" section names the toggle "Switch to light theme" (its twin is "Switch to dark theme") and says icons are inline SVG. `docs/dashboard/mockup.html` holds the moon icon (dark theme, "Switch to light theme") and the sun icon (light theme, "Switch to dark theme") as `<svg viewBox="0 0 16 16">` paths. "What steps 13 and 14 take from here" gives step 13 the colour tokens, both sets, and the logo rule.
- **Page:** `factory/dashboard.html` links `dashboard/dashboard.css` in `<head>`, then has `<header>` with `.brand` (logo and `#version`) and `.meta` (`#view-link`, `#repo`, `#status`). It loads `dashboard/main.js` once as `type="module"` at the end of `<body>`. The server serves the same page at `/archived-jobs` (`factory/lib/dashboard_server.py`), so a header button appears in both views without extra work. The page is served with no Content-Security-Policy.
- **Close button pattern:** `.close` in the CSS (32px, `--line` border, `--muted` text, `--text` and `--muted` border on hover) and `.card-act:focus-visible` (2px `--active` outline, 2px offset) are the styles the toggle should copy. The `icon-btn` class is step 14's and must not be added.
- **Installed files:** `manifest.json` lists every file under `factory/dashboard/`. `tests/test_dashboard.py::DashboardModulesTest` fails when a file in that folder is not listed, and checks that `main.js` is loaded once as a module. `tests/dashboard_page.py` `FILES` lists the folder's files for `source()`.
- **Tests:** ADR 12 (`docs/adr/0012-tests-are-grouped-by-what-they-run.md`) puts dashboard tests in `test_dashboard*` files. Browser tests drive `agent-browser` through a per-test `--session` (see `tests/test_dashboard_browser_archive.py`: `setUp`, `browse`, `eval`, `wait_for`, `serve`, `open_board`, `open_archive`). Each test uses a fresh session, so `localStorage` starts empty. `agent-browser` emulates the system setting with `--color-scheme light|dark` or the `media light|dark` command. `tests/test_dashboard_browser.py::test_the_page_applies_its_stylesheet` reads `--bg` from the page. The plan's goal requires that `tests/test_dashboard.py` "matches no string in the page's JavaScript", so behaviour is tested in the browser and the source test reads only the CSS and HTML.
- **Phone header:** `tests/test_dashboard_browser_archive.py::test_the_header_items_stay_on_one_line_each_on_a_phone` checks that `#view-link`, `#repo` and `#status` each stay on one line at 360px and 390px with no sideways scroll. The new button must keep that true.
- **Plan and devlog:** the step's pair is `docs/dashboard/PLAN.md` (row `| DSB | 13 | Light mode | ... | todo |`, with Status cells written as `done YYYY-MM-DD (#n)`) and `docs/dashboard/DEVLOG.md` (dated `## YYYY-MM-DD: Step N, <name> (#n)` entries with bold-lead bullets). Its "Docs to update" table has one row for step 13: `README.md`, "Light mode and the toggle." The dashboard paragraphs of `README.md` are lines 36 to 47.

## Requirements
1. **Token blocks.** `factory/dashboard/dashboard.css` starts with exactly two token blocks, in this order:
   - `:root { ... }` holds the dark set and is the default.
   - `:root[data-theme="light"] { ... }` holds the light set.

   Each block defines every variable in both colour tables of `docs/dashboard/DESIGN.md` with that block's value from the table: the 14 existing names plus `--btn`, `--btn-text`, `--scrim`, `--glow` and the twelve `--grad-*`. Values are copied exactly. Each block also sets `color-scheme` (`dark` and `light`). `--mono` stays in `:root` only, unchanged.
2. **No colour outside the token blocks.** Below the two token blocks, no declaration holds a literal colour. That means no hex (`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`), no colour function (`rgb(`, `rgba(`, `hsl(`, `hsla(`, `hwb(`, `lab(`, `lch(`, `oklab(`, `oklch(`, `color(`) and no named colour. The allowed colour values are `var(--...)`, `color-mix(...)` whose colour arguments are only `var(--...)` or `transparent`, and the keywords `transparent`, `currentColor`, `inherit`, `initial`, `unset` and `none`. `.scrim` uses `background: var(--scrim)`.
3. **Theme choice before paint.** Add `factory/dashboard/theme.js` and load it from `<head>` of `factory/dashboard.html`, right after the stylesheet link, as a classic script: `<script src="dashboard/theme.js"></script>`, with no `type="module"`, `defer` or `async`. It runs before `<body>` is parsed and sets `document.documentElement.dataset.theme`:
   - to the stored choice when `localStorage` holds `light` or `dark` under one fixed key;
   - otherwise to `light` when `matchMedia('(prefers-color-scheme: light)')` matches, and to `dark` in every other case.

   If `localStorage` throws, the page falls back to the system setting and never shows a script error. The page keeps no inline `<script>` or `<style>` body.
4. **Toggle button.** `<header>` gets one `<button type="button" id="theme-toggle" class="theme-toggle">` in `.meta`, after `#status`.
   - In dark it shows the moon SVG from `mockup.html` and its `aria-label` and `title` are both "Switch to light theme". In light it shows the sun SVG, and both read "Switch to dark theme".
   - Icons are inline SVG with `aria-hidden="true"`, drawn with `currentColor`. No emoji or text glyph.
   - A click (and so Enter or Space) flips `data-theme` on `<html>`, stores the new value under the same key, and updates the name and icon.
   - The handler lives in `theme.js`. `main.js` is unchanged unless it has to be touched.
   - It is styled like `.close`: a 32px square with a `--line` border, `--muted` icon, and `--text` and `--muted` border on hover. Focus shows a 2px `--active` outline with a 2px offset.
   - It appears on both `/dashboard.html` and `/archived-jobs`, since they are the same page.
   - At 360px and 390px wide, `#view-link`, `#repo` and `#status` still sit on one line each with no sideways scroll.
5. **Logo.** In dark, `.logo` keeps `mix-blend-mode: lighten` and has no filter. Under `:root[data-theme="light"]`, `.logo` has `filter: invert(1)` and `mix-blend-mode: multiply`. No new image file, and the 44px height is unchanged (the 40px size is step 14's).
6. **Installed file lists.** Add `factory/dashboard/theme.js` to `manifest.json` `files`, beside the other dashboard files. Add `theme.js` to `FILES` in `tests/dashboard_page.py` and fix its docstring's file count.
7. **Source tests** in `tests/test_dashboard.py`. They read only the CSS and HTML, never strings in the JavaScript.
   - One test finds the two token blocks at the top of `dashboard.css`, strips comments and quoted strings from the rest, and fails on any literal colour from requirement 2. For named colours it checks declaration values for at least the 16 basic CSS names (black, silver, gray, white, maroon, red, purple, fuchsia, green, lime, olive, yellow, navy, blue, teal, aqua).
   - The same test, or a sibling, runs the same scan on a copy of the CSS with `color: #fff;` added inside a rule after the token blocks, and asserts that the scan reports it.
   - A test checks that both token blocks define the same set of colour variable names, and that `--bg` is `#141414` in the dark block and `#e8e6df` in the light block.
   - A test checks that `<head>` of `dashboard.html` loads `dashboard/theme.js` as a classic script (no `type="module"`, `defer` or `async`), before `</head>`, and that the page has no `<script>` element with a body.
8. **Browser tests** in a new file, `tests/test_dashboard_browser_theme.py`, which copies the harness pattern of `tests/test_dashboard_browser_archive.py` and fails with the existing `MISSING` message when `agent-browser` is absent. It must not import another test file: a shared helper goes in a non-test module. It covers:
   - (a) under a light system setting with no stored choice, `getComputedStyle(document.body).backgroundColor` is `rgb(232, 230, 223)`, and the toggle is named "Switch to dark theme";
   - (b) under a dark system setting, it is `rgb(20, 20, 20)` and the toggle is named "Switch to light theme";
   - (c) under a light setting, one click on the toggle makes the background `rgb(20, 20, 20)`, and after a reload it is still `rgb(20, 20, 20)` with the name "Switch to light theme";
   - (d) under a dark setting, Enter on the focused toggle switches to light, and a reload keeps light (the stored choice beats the system setting);
   - (e) the logo's computed `filter` and `mix-blend-mode` are `invert(1)`/`multiply` in light and `none`/`lighten` in dark;
   - (f) `/archived-jobs` has the toggle and follows the stored choice.
9. **README.** The `README.md` dashboard section describes light mode and the toggle, written by the prose-writer from the Docs brief.
10. **Plan and devlog.** In `docs/dashboard/PLAN.md`, the step 13 row's Status changes from `todo` to `done <build date> (#436)`, with no other text in the row changed. In `docs/dashboard/DEVLOG.md`, a new entry is added at the end: `## <build date>: Step 13, light mode (#436)`, with bold-lead bullets on the tokens, the theme script and why it is a classic script in `<head>`, the toggle, the logo, the scrim token and the tests.

## Files
- factory/dashboard/dashboard.css
- factory/dashboard/theme.js
- factory/dashboard.html
- manifest.json
- tests/dashboard_page.py
- tests/test_dashboard.py
- tests/test_dashboard_browser_theme.py
- README.md
- docs/dashboard/PLAN.md
- docs/dashboard/DEVLOG.md

## Docs brief
### README.md
- Section: the dashboard paragraphs under "Watch the jobs on the dashboard" (lines 36 to 47). Add one short paragraph after the archive paragraph (the one that starts "The dashboard page does the same from the browser").
- Facts it must state: the dashboard has a dark and a light theme. With no choice made, it follows the system's light or dark setting. A button at the right of the header switches the theme, and its screen-reader name says which theme it switches to ("Switch to light theme" or "Switch to dark theme"). The browser remembers the choice in its local storage, so it wins over the system setting on later visits, and the page opens straight in that theme with no flash of the other. The toggle is on both the board and the archive.
- Don't mention CSS variable names, file names or step numbers. Don't describe the step-14 redesign.

## Acceptance criteria
1. [build] `dashboard.css` opens with a `:root` block and a `:root[data-theme="light"]` block. Each defines all 30 colour variables from both DESIGN.md tables with the exact values, plus `color-scheme`. Verify: `python3 -m unittest tests.test_dashboard -k token` passes, and `grep -c -- '--scrim:' factory/dashboard/dashboard.css` and the same for `--glow:`, `--btn-text:` and `--grad-info-3:` each print `2`.
2. [build] No literal colour appears below the token blocks, and `.scrim` uses `var(--scrim)`. Verify: `python3 -m unittest tests.test_dashboard` passes, and `grep -n 'rgba(5, 6, 10' factory/dashboard/dashboard.css` prints nothing.
3. [build] The colour scan fails when `color: #fff;` is added to a rule. Verify: the self-check in `tests/test_dashboard.py` passes. Also, manually add `  .card { color: #fff; }` at the end of `factory/dashboard/dashboard.css`, run `python3 -m unittest tests.test_dashboard`, see a failure naming the literal, then revert the line.
4. [build] `dashboard.html` loads `dashboard/theme.js` in `<head>` as a classic script and has no inline script body. `theme.js` is in `manifest.json`. Verify: `python3 -m unittest tests.test_dashboard` passes, including `DashboardModulesTest`, and `grep -n 'theme.js' factory/dashboard.html manifest.json` shows one line in each.
5. [build] Under a light system setting with nothing stored, the page background is DESIGN.md's light `--bg`, `rgb(232, 230, 223)`. Verify: `python3 -m unittest tests.test_dashboard_browser_theme` passes (case a).
6. [build] Under a dark system setting the background is `rgb(20, 20, 20)` and the toggle reads "Switch to light theme". Verify: `python3 -m unittest tests.test_dashboard_browser_theme` passes (case b).
7. [build] From light, one click on the toggle and a reload leave the page dark. Verify: `python3 -m unittest tests.test_dashboard_browser_theme` passes (case c).
8. [build] The toggle works from the keyboard, and a stored choice beats the system setting after a reload. Verify: `python3 -m unittest tests.test_dashboard_browser_theme` passes (case d).
9. [build] The logo uses `invert(1)` with `multiply` in light and `lighten` with no filter in dark. Verify: `python3 -m unittest tests.test_dashboard_browser_theme` passes (case e).
10. [build] `/archived-jobs` shows the toggle and the stored theme. Verify: `python3 -m unittest tests.test_dashboard_browser_theme` passes (case f).
11. [build] The phone header still holds each item on one line with the new button. Verify: `python3 -m unittest tests.test_dashboard_browser_archive -k phone` passes.
12. [build] The step is closed in the plan and logged. Verify: `grep -n '| DSB | 13 |' docs/dashboard/PLAN.md` ends in `| done <date> (#436) |`, and `grep -n 'Step 13, light mode (#436)' docs/dashboard/DEVLOG.md` prints the new heading as the last `## ` entry.
13. [prose] `README.md` describes light mode: it follows the system setting, a header button switches it, the choice is remembered and wins on later visits with no flash, and the toggle is on the board and the archive. Verify: read the new paragraph after "The dashboard page does the same from the browser" in `README.md`.

## Out of scope
- Everything step 14 owns: the type, spacing, shape and radius tokens (`--sans`, `--text-*`, `--space-*`, `--radius-*`, `--tint`), the DM Sans font file, the layout and component restyle, gradient borders actually drawn on cards, the glow, the 40px logo, the `views` and `icon-btn` classes, the 376px column, and moving the totals to the header. The `--btn`, `--glow` and `--grad-*` variables are defined now and used by no rule yet.
- Changing any existing chip tint percentage, the done card's `opacity: .72`, or other rules beyond moving them onto tokens.
- Following a system theme change live while the page is open. The choice is read at load.
- A third "follow system" toggle state, or a way to clear the stored choice.
- Any inline `<script>` or `<style>` in `dashboard.html`, and any string-matching test of the page's JavaScript in `tests/test_dashboard.py`.
- Changes to `factory/lib/dashboard_server.py`, `factory/bin/dashboard`, `factory/project.md`, `docs/dashboard/DESIGN.md`, `docs/dashboard/mockup.html` or `docs/assets/dashboard.png` (the screenshot is retaken in step 14).
- A CHANGELOG entry: the plan's Docs to update table lists only `README.md` for step 13.

## Assumptions
- **A `data-theme` attribute is always set by script.** This gives exactly two token blocks, as the step asks, instead of a third `@media (prefers-color-scheme: light)` copy of the light set. Reason: "the two token blocks" in the Tasks. The page already needs JavaScript to draw anything.
- **The theme script is a separate classic file, not inline.** The plan's goal requires that `dashboard.html` holds no inline `<script>` body. A blocking script in `<head>` still runs before first paint.
- **The `localStorage` key** is the builder's choice of one fixed name (for example `factory-theme`) holding `light` or `dark`. Any other value is ignored. Reason: no doc names it.
- **The toggle copies `.close`'s look** rather than step 14's 32px pill `icon-btn`. Reason: intake leaves the `icon-btn` class to step 14.
- **Adding `color-scheme`** to each token block is part of "the colour tokens". Without it, scrollbars and form controls stay dark on the light page. It is a keyword, not a colour value.
- **Allowed colour keywords** are `transparent`, `currentColor`, `inherit`, `initial`, `unset` and `none`, as intake asked the spec to decide. The named-colour scan covers the 16 basic CSS names, a practical subset of the full list.
- **PLAN status cell** uses `(#436)`, the issue number, because the PR number is not known when the builder writes it. Earlier rows show the PR number. The approver may ask for the PR number instead.
- Proposal (not for this job): after step 14 lands, a follow-up could widen the named-colour scan to the full CSS Color 4 list.
