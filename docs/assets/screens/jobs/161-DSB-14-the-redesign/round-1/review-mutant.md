VERDICT: CHANGES

## Summary
- Reviewed 0cc604a53e0e44a0fa0171d671ec6bb6cdd7a8fe
- Static pass: the new drawer state (`markOpen` in drawer.js) is checked for one card only, `008-approved`. Nothing checks the `Merged` PR status tone, the other drawer states, or clearing the state when the card has none. The reduced-motion card rule is not pinned either.
- Ran 10 mutants: 6 killed, 4 survived. Three survivors are in the drawer state and PR status code, and one is in the reduced-motion CSS.
- A PASS covers only the mutants listed below. This review is CHANGES.

## Findings
1. [build] [SURVIVED] The Merged PR status chip is never checked for its own tone. Mutant: factory/dashboard/board.js:41, `{ Mergeable: 'PASS', Conflict: 'bad', Merged: 'merged' }` → `{ Mergeable: 'PASS', Conflict: 'bad' }`. Input: a job whose PR answer is `{"state": "MERGED"}`, so board.json has `pr_status: "Merged"`. Wrong output it allows: the chip reads `Merged` but looks like Draft/Open/Closed (muted text, line border), not `--merged` on its tint, and the tests still pass.
   Assert: a job with a merged PR shows a `chip pr-status merged` on its card and in the drawer header, in the merged colour, and this differs from the Open chip.
2. [build] [SURVIVED] Nothing checks that the drawer state is cleared when the open card has no state. Mutant: factory/dashboard/drawer.js:38, `else delete document.querySelector('.drawer').dataset.state` → line removed. Input: open `008-approved`, then click `010-merged` (done, so no gradient state). Wrong output it allows: the drawer for the merged job keeps the green approved state line and wash from the card opened before it.
   Assert: after opening a stateful card and then a card that is not live, approved, needs-human or needs-info, `.drawer` has no `data-state` and its top line is `--line`.
3. [build] [SURVIVED] Only the `approved` drawer state is checked. Mutant: factory/dashboard/drawer.js:15, `const STATES = ['live', 'approved', 'needs-human', 'needs-info']` → `const STATES = ['approved']`. Input: open the drawer for `001-intake` (live), `009-needs-human` or `002-needs-info`. Wrong output it allows: those drawers get no state line or wash (the plain `--line`), which breaks spec requirement 17.
   Assert: opening `001-intake`, `009-needs-human` and `002-needs-info` gives `.drawer` the `data-state` `live`, `needs-human` and `needs-info`, and each state line shows that card's gradient.
4. [build] [SURVIVED] Nothing checks that reduced motion stops the card transition. Mutant: factory/dashboard/dashboard.css:286, `... { animation: none; } .card { transition: none; } }` → `... { animation: none; } }`. Input: a browser with `prefers-reduced-motion: reduce` hovering a card. Wrong output it allows: the card still animates its background and border on hover, although the build says reduced motion turns the card transition off. Low impact, because the transition is colour only, not movement.
   Assert: under `prefers-reduced-motion: reduce` the card's computed `transition` is none, or the source test for the reduced-motion rule includes `.card { transition: none; }`.

## Mutants
- factory/dashboard/board.js:41: `Merged: 'merged'` → removed. Tests: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_board tests.test_dashboard_browser_drawer`. survived
- factory/dashboard/drawer.js:38: `else delete ...dataset.state` → removed. Tests: same three modules. survived
- factory/dashboard/drawer.js:15: `STATES = ['live', 'approved', 'needs-human', 'needs-info']` → `['approved']`. Tests: same three modules. survived
- factory/dashboard/drawer.js:116: `markOpen()` in `closeDrawer` → removed. Tests: `python3 -m unittest tests.test_dashboard_browser_board`. killed (open card test: `['008-approved'] != []`)
- factory/dashboard/drawer.js:42: `markOpen()` at the top of `refreshDrawer` → removed. Tests: `python3 -m unittest tests.test_dashboard_browser_board`. killed (timed out waiting for the card to be marked open)
- factory/dashboard/main.js:21: `.textContent = board.archived` → `.textContent = 0`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed
- factory/dashboard/main.js:22: `$(ARCHIVE ? 'view-archive' : 'view-board')` → `$('view-board')`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive tests.test_dashboard_browser_theme`. killed (3 failures)
- factory/dashboard/board.js:159: `${board.jobs.length} archived` → `${board.jobs.filter((j) => j.live).length} archived`. Tests: `python3 -m unittest tests.test_dashboard_browser_archive`. killed
- factory/dashboard/board.js:117: `role="img"` on the pulse → removed. Tests: `python3 -m unittest tests.test_dashboard_browser_board`. killed (both theme subtests)
- factory/dashboard/dashboard.css:286: `.card { transition: none; }` in reduced motion → removed. Tests: `python3 -m unittest tests.test_dashboard`. survived

## Judged claims
None.

## Notes
- 5: `viewSwitch` sets `aria-current` but never removes it. That is harmless now, because each view is its own page load, but a test would not notice if the page switched views without a reload.
- 4: removing `c !== cardEl &&` in `markOpen`'s cleanup is equivalent: the class is added straight back. I did not plant it.
- 4: most of the CSS rewrite (the gradient borders, icon-btn sizes, the 44px phone buttons, the square error dot, the file tone shapes) is checked only by the builder's visual comparison (AC 16), and no automated test covers it. That is expected for visual work, and it is the reason the CSS got a single mutant.
- Brittle: the HEADER check in tests/test_dashboard_browser_archive.py accepts text-node tops within 8px. A wrap whose line height is under 8px would pass. That is unlikely at these font sizes, but the threshold is tied to the font.
- Brittle: `DashboardTypeTest` finds sizes with a regex over `font`, `font-size` and `--text-*`. A size set through `calc()` or `em`/`rem` cannot be under-11px-checked by it.

## Where I ran
- Worktree: .worktrees/161-DSB-14-the-redesign-mutant
- Ran: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser_board tests.test_dashboard_browser_drawer tests.test_dashboard_browser_archive` on the unmutated tree → 88 tests OK
- Ran: m1 board.js:41 Merged tone → survived (OK)
- Ran: m2 drawer.js:38 delete data-state → survived (OK)
- Ran: m3 drawer.js:15 STATES → survived (OK)
- Ran: m4 drawer.js closeDrawer markOpen → killed (1 failure)
- Ran: m5 drawer.js refreshDrawer markOpen → killed (1 failure)
- Ran: m6 main.js:21 archived count → killed (1 failure)
- Ran: m7 main.js:22 aria-current → killed (3 failures)
- Ran: m8 board.js:159 archived totals → killed (1 failure)
- Ran: m9 board.js:117 pulse role → killed (2 failures)
- Ran: m10 dashboard.css:286 reduced-motion card transition → survived (OK)
- No mutant: factory/dashboard.html → markup only. The switch, the close icon and the totals position are covered through the main.js and board.js mutants and the icon-button test.
- No mutant: manifest.json, factory/dashboard/dm-sans-latin.woff2, factory/dashboard/dm-sans-OFL.txt → data files, checked by the install test and `cmp`
- No mutant: README.md, docs/dashboard/DESIGN.md, docs/dashboard/PLAN.md, docs/dashboard/DEVLOG.md → Markdown, static pass only
- No mutant: tests/*.py → test code. Its subject code was mutated above.
