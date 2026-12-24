VERDICT: CHANGES

## Summary
- Reviewed dfdb554bd409a7baeb8af6f8f65929abfaa2543e
- Static pass: no test covers the two defensive paths in `theme.js` (a stored value that is not `light` or `dark`, and `localStorage` throwing). The token test checks only `--bg` of the 30 values in each block. No test looks at the scrim's colour or the toggle's focus ring.
- Ran 10 mutants by hand (the project has no `## Mutation` command). 5 were killed and 5 survived.
- A PASS would cover only the mutants listed below. This review is CHANGES.

## Findings
1. [build] [SURVIVED] A stored value that is not light or dark is not ignored. Mutant: factory/dashboard/theme.js:10, `return value === 'light' || value === 'dark' ? value : null` → `return value`. Input: `localStorage['factory-theme'] = 'blue'` (or any stale or garbage value) under a light system setting. Wrong output it allows: `<html data-theme="blue">`, so the page opens dark with "Switch to light theme" when it should follow the system and open light.
   Assert: with an unknown stored value and a light system setting, the page background is `rgb(232, 230, 223)` and the toggle reads "Switch to dark theme" (requirement 3: only `light` or `dark` count).
2. [build] [SURVIVED] Blocked storage does not fall back to the system setting. Mutant: factory/dashboard/theme.js:11, the catch's `return null` → `return 'dark'`. Input: `localStorage.getItem` throws (storage blocked, as in some private modes) under a light system setting. Wrong output it allows: the page opens dark instead of light. No test runs the page with storage that throws, so a regression here (including a bare uncaught throw that leaves no `data-theme` and no toggle handler) goes unseen.
   Assert: with `localStorage` access throwing (for example, stubbed in an init script before the page loads), a light system setting shows the light background, the toggle still switches the theme on click, and the page logs no script error (requirement 3).
3. [build] [SURVIVED] Token values other than `--bg` are not checked against DESIGN.md. Mutant: factory/dashboard/dashboard.css:38, light `--panel: #f0eee8;` → `--panel: #f0eee9;`. Input: the light theme. Wrong output it allows: any of the other 29 colour values in either block can drift from the design tables (here the light panel colour) and every test still passes.
   Assert: every colour variable in each token block equals its dark or light value in the two "Colour tokens" tables of `docs/dashboard/DESIGN.md` (requirement 1: values copied exactly), for example by parsing the tables and comparing all 30 names in each block.
4. [build] [SURVIVED] The drawer scrim is not checked to use the scrim token. Mutant: factory/dashboard/dashboard.css:246, `background: var(--scrim);` → `background: var(--bg);`. Input: open a card's drawer in either theme. Wrong output it allows: an opaque page-coloured overlay hides the board instead of the translucent scrim, and the colour scan still passes because `var(--bg)` is not a literal.
   Assert: with the drawer open, the scrim's computed background is the theme's scrim colour (`rgba(0, 0, 0, 0.6)` in dark and `rgba(22, 21, 15, 0.35)` in light), or the source test checks that `.scrim` declares `background: var(--scrim)` (requirement 2).
5. [build] [SURVIVED] The toggle's keyboard focus ring is not checked. Mutant: factory/dashboard/dashboard.css:108, `outline: 2px solid var(--active);` → `outline: none;`. Input: Tab to the theme toggle. Wrong output it allows: a keyboard user gets no visible focus on the toggle.
   Assert: when the toggle has keyboard focus, its computed outline is 2px solid in the theme's `--active` colour with a 2px offset (requirement 4).

## Mutants
- factory/dashboard/theme.js:10: `value === 'light' || value === 'dark' ? value : null` → `value`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. survived
- factory/dashboard/theme.js:23: `.matches ? 'light' : 'dark'` → `.matches ? 'dark' : 'dark'`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (4 failures)
- factory/dashboard/theme.js:32: dropped `localStorage.setItem(KEY, root.dataset.theme)`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (3 failures)
- factory/dashboard/theme.js:11: catch `return null` → `return 'dark'`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. survived
- factory/dashboard/theme.js:29: dropped `name(button)` in the click handler. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (3 failures)
- factory/dashboard/dashboard.css:87: light `.logo { filter: invert(1) }` → `filter: none`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (1 failure)
- factory/dashboard/dashboard.css:246: `.scrim background: var(--scrim)` → `var(--bg)`. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme tests.test_dashboard_browser`. survived
- factory/dashboard/dashboard.css:38: light `--panel: #f0eee8` → `#f0eee9`. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme`. survived
- factory/dashboard/dashboard.css:114: `.theme-toggle .sun, :root[data-theme="light"] .theme-toggle .moon { display: none; }` → `.theme-toggle .sun { display: none; }`. Tests: `python3 -m unittest tests.test_dashboard_browser_theme`. killed (3 failures)
- factory/dashboard/dashboard.css:108: `.theme-toggle:focus-visible outline: 2px solid var(--active)` → `outline: none`. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme`. survived

## Judged claims
None.

## Notes
- Rating 4: the `setItem` catch in the click handler (theme.js:33-35) has no test. If storage blocks writes, a click should still flip the theme for the session. Finding 2's blocked-storage test would cover it too.
- Rating 3: the toggle's hover style (`--text` colour, `--muted` border) and its 32px size are not asserted. These are cosmetic.
- Rating 3: `colour_literals` only scans values that follow `{` or `;`, and it covers only the 16 basic named colours. The spec accepts that limit for now.
- Brittle: the `TOKENS` regex in `tests/test_dashboard.py` depends on the exact two-space indent and newline layout of the CSS. A reformat that changes no colour would break the token test with "does not open with the token blocks".

## Where I ran
- Worktree: .worktrees/160-DSB-13-light-mode-mutant
- Ran: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_theme` on the unmutated tree → 42 tests OK
- Ran: 10 mutants, one at a time, through a script in the scratch git folder. Each restored the file and confirmed `git status --porcelain` was empty → 5 killed, 5 survived (see Mutants)
- No mutant: factory/dashboard.html → markup only (the script tag and the button). The head-script source test and the browser toggle tests cover it.
- No mutant: manifest.json, tests/dashboard_page.py → file lists. `DashboardModulesTest` checks them.
- No mutant: README.md, docs/dashboard/PLAN.md, docs/dashboard/DEVLOG.md → Markdown, static pass only
- No mutant: tests/test_dashboard.py, tests/test_dashboard_browser_theme.py → test code. The mutants went into the code these tests exercise.
