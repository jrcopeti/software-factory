# Card links, one working pulse and a currency toggle

> Issue #502: DSB-14a-Card links, one working pulse and a currency toggle

## Summary
- Spec for dashboard epic step 14a, built as written. Intake accepted the step with no rescope.
- The card and the drawer get the links `Issue #`, `PR #`, `PR Tour`, then the status chip. The tour path comes from `board.py`, so the page's `HEAD` lookup goes away.
- Other changes: the bare token figure, one working pulse (`breathe` and `.chip.wait` go), and a euro/dollar toggle fed by a new `dashboard.eur_per_usd` key that the server reads. Drawer times become `DD/MM/YYYY HH:MM:SS`.
- The job touches `factory/lib/*` and `factory/project.md`, so it stops at `needs-human`. Adding the key to the protected `factory/config.json` is left to the owner after the merge.
- Only `README.md` and `templates/README.md` are prose files. `CHANGELOG.md`, `DESIGN.md`, `project.md`, `PLAN.md` and `DEVLOG.md` are the builder's.

## Context
- **Links.** `links(job)` in `factory/dashboard/board.js` builds `issue #<n>` (lower case), then `PR #<n>`, then `prStatusChip(job)`. `.links` in `factory/dashboard/dashboard.css` is `display: flex` with no wrap. The drawer adds the tour through `drawerLinks()` in `factory/dashboard/drawer.js`, which reads the `tours` map that `findTour()` in `factory/dashboard/load.js` fills with a `HEAD` fetch of `jobs/<id>/pr-tour/tour-<pr>.html`. `refreshDrawer()` calls it on every refresh. When `findTour`/`tours` go, `load.js` keeps only `fetchText`.
- **Board model.** `card(folder, job, answers)` in `factory/lib/board.py` builds each card that `board()` and `job_files()` return. It is shared by `board.json` and `job/<id>.json`, so a `tour` field added there reaches the card, the drawer header (`drawHeader(card)`) and the archive view. `open_pr(job)` already holds the check "`type(pr) is int and pr > 0`". The new tour rule uses the same check but ignores the stage, unlike `open_pr`. `board.py` imports only `reports` and reads no config (Decision "board.py needs no config").
- **Server.** `factory/lib/dashboard_server.py` reads `factory/config.json` itself (`FACTORY / "config.json"`), as `cache_seconds(config)` / `read_cache_seconds()` do: a pure function of the parsed config with a fallback on a bad file. `Handler.do_GET` answers `/board.json` (both views) with `board(...)`. The server already sandboxes tour pages (`TOUR_PAGE`, `is_tour_page`), and `do_HEAD` stays: it serves the server's own HEAD handling, not the page's lookup.
- **Tokens.** `tok(n)` in `board.js` returns `870 tok` / `12.3k tok` / `1.2M tok`. `tokenSpan()` uses it for the card. `render()` uses it for the header total: `${count} · $${cost} API-equivalent · ${tok(board.tokens)}`.
- **Chips.** `chip(label, v, waiting, ...)` in `board.js` gives a pending chip the class `wait` while its stage runs (`roundRow` passes `round.current && job.stage === 'gate'|'review'`). In CSS, `.chip.wait` animates `breathe`, and `.chip.stage-run` (the builder/prose badge from `stageBadge`) has a solid `--active` border and text plus `pulse`. The reduced-motion rule lists `.pulse, .chip.wait, .chip.resolver-run, .chip.stage-run`. `@keyframes breathe` sits beside `pulse`. In `tests/test_dashboard.py`, `test_every_pulsing_class_stops_under_reduced_motion` matches `(?:pulse|breathe)` and `test_chip_classes_for_every_verdict` expects `.chip.wait`.
- **Costs.** The card meta writes `$${Number(job.cost).toFixed(2)}`. `drawHeader()` writes `$${Number(card.cost).toFixed(2)}` into `#d-num`. `render()` writes the header total.
- **Theme toggle pattern to reuse.** `factory/dashboard/theme.js` and `#theme-toggle` in `factory/dashboard.html` (inside `.bar-end`, after `#status`). The button is an `icon-btn` named for the state it switches to (`aria-label` and `title`). The choice goes in `localStorage` under one key, and every storage call is wrapped in `try`, so blocked storage lasts until reload. `tests/test_dashboard_browser_theme.py` has `BLOCK_STORAGE`, an init script that makes `localStorage` throw.
- **Drawer times.** `drawHeader()` writes `Started ${new Date(card.started).toLocaleString()} · Ended …` into `#d-times`. The archive card's `ended <toLocaleDateString>` in `board.js` stays as it is.
- **Fixtures.** `tests/fixtures/dashboard-jobs/` has eleven jobs. `010-merged` has `"pr": 10` and no `pr-tour/` folder. The fixture recipe is in `factory/project.md` under "Dashboard fixtures".
- **Harness.** `build_repo_from_scratch()` in `tests/harness.py` copies the real `factory/config.json` and pops owner keys (`auto_merge`, `brain`, `pr_body`) so tests see the shipped defaults.
- **Tests (ADR 12).** Board-model unit tests go in `tests/test_dashboard_board.py`, server tests in `tests/test_dashboard_server.py` and source-text tests in `tests/test_dashboard.py`. Browser tests go in the `tests/test_dashboard_browser*.py` files: board and header in `_board`, drawer in `_drawer`, archive in `_archive`. Existing browser tests read `issue #`, `tok` and `PR tour` and need to follow the new text (`test_the_drawer_links_the_pr_tour_only_when_it_exists` in `tests/test_dashboard_browser.py`, and others in `_board`, `_drawer`, `_archive`).
- **Docs.** `README.md` describes the card (`870 tok`, `0 tok`, the status chip "after the PR link", drawer times "in local time"). It also has the Configuration table, which `tests/test_config_readme.py` checks against `templates/config.json`. `templates/README.md` item 18 describes the `dashboard` block. `docs/dashboard/DESIGN.md` has the Chip section's Pending and Motion lines. `CHANGELOG.md` has `## Unreleased` with `### Added` / `### Changed`.

## Requirements
1. **Links.** In `links(job)` in `factory/dashboard/board.js`, the row reads, in order: a link `Issue #<n>`, a link `PR #<n>` when the job has a PR, a link `PR Tour` when the card has `tour`, then the PR status chip when there is one. The same function draws the card and the drawer (`#d-links`). `drawerLinks()` goes. The tour link uses the existing `link()` helper (new tab, `rel="noopener"`). `.links` in `dashboard.css` gets `flex-wrap: wrap`, so a narrow card with all four items has no sideways scroll.
2. **Tour field.** `card()` in `factory/lib/board.py` adds `"tour"`. Its value is `jobs/<folder name>/pr-tour/tour-<pr>.html` when the job's `pr` is a positive int (`type(pr) is int and pr > 0`, so a bool, a float, a string, 0 or a negative get none) and that file exists in the job folder, in any stage, archived jobs included. Otherwise the value is `None`. `board.py` still imports only `reports` and reads no config.
3. **No HEAD from the page.** `findTour` and `tours` are removed from `factory/dashboard/load.js` and `factory/dashboard/drawer.js`, including the `findTour(job).then(...)` call in `refreshDrawer()`. `grep -rcE 'HEAD|findTour' factory/dashboard/` prints 0 for every file.
4. **Tokens.** The card's token figure is the bare compact number (`870`, `12.3k`, `1.2M`) with the same four-count tooltip. The header total ends `· <compact> tokens` (`1.2M tokens`, `0 tokens`).
5. **One working look.** A gate or reviewer chip that is pending while its stage runs gets the class `stage-run`, the builder badge's class: solid `--active` border and text, `pulse` animation. A pending chip whose stage is not running keeps the plain dashed `--faint` look and has no animation. Delete the `.chip.wait` rule and `@keyframes breathe`, and drop `.chip.wait` from the reduced-motion rule. Under `prefers-reduced-motion: reduce`, `.chip.stage-run` still has no animation. The card's top `.pulse` dot stays. The chip's tooltip stays `<reviewer>: <verdict>`.
6. **Rate.** `factory/lib/dashboard_server.py` gets a pure function in the shape of `cache_seconds`. It returns `dashboard.eur_per_usd` from a parsed config when it is an int or float, not a bool, finite and above 0, and `None` otherwise (missing key, missing or non-object `dashboard` block, string, bool, 0, negative, NaN, infinity). The server reads `factory/config.json` (`FACTORY / "config.json"`) on each `GET /board.json`. An unreadable or unparsable file gives `None`, and the server keeps starting with a broken config. `board.json`, in both the board and the archive view, carries the key `eur_per_usd` with that value (a number or `null`). `board.py` is not given the config: the handler adds the key to `board()`'s result.
7. **Template.** `templates/config.json` gets `"eur_per_usd": 0.92` in its `dashboard` block.
8. **Currency toggle.** `factory/dashboard.html` gets a button `#currency-toggle` (an `icon-btn` like the theme toggle) in `.bar-end`, right before `#theme-toggle`. Its text is the symbol of the currency on screen, `€` or `$`. Its `aria-label` and `title` name the currency it switches to: `Switch to dollars` when euro shows, `Switch to euro` when dollars show. The choice is kept in `localStorage` under one key (`factory-currency`, values `eur` or `usd`), and any other stored value counts as no choice. With no choice the page shows euro. Every storage call is wrapped in `try`, so with storage blocked a click lasts until reload. A click redraws at once from the last `board.json`, without waiting for the next poll. The logic lives in the existing modules (`board.js` for formatting, `main.js` for the button), with no new file.
9. **What converts.** With a usable rate, the card's cost (board and archive), the drawer header's cost in `#d-num`, and the header total all show the chosen currency: `€` or `$` then the amount to 2 decimals, where euro is `usd × rate`. The header total converts the dollar sum (`€<sum × rate>`) and keeps the words `API-equivalent`. The rate is taken from the latest `board.json`.
10. **No rate.** When `board.json`'s `eur_per_usd` is `null` or missing, every cost shows in dollars whatever is stored, and the toggle has the `hidden` attribute.
11. **Dollars stay in files.** `job.json`, the reports and every Python cost field stay in dollars. Only the page converts.
12. **Drawer times.** `#d-times` reads `Started DD/MM/YYYY HH:MM:SS` and, once ended, ` · Ended DD/MM/YYYY HH:MM:SS`. Each part is zero-padded and built from the `Date`'s local getters (`getDate`, `getMonth() + 1`, `getFullYear`, `getHours`, `getMinutes`, `getSeconds`), on a 24-hour clock with no AM or PM. `factory/dashboard/drawer.js` holds no `toLocale` call. The archive card's `ended <date>` in `board.js` is unchanged.
13. **Fixtures.** Add `tests/fixtures/dashboard-jobs/010-merged/pr-tour/tour-10.html`, a small static HTML page with no script, so the fixture board shows a tour link on a Done card. The other fixture files are unchanged, so the board still has eleven jobs.
14. **Fixture recipe.** In `factory/project.md` "Dashboard fixtures", after `cp factory/config.json "$tmp/factory/"`, add one copy-pasteable command that sets `dashboard.eur_per_usd` in `$tmp/factory/config.json`. Take the value from `templates/config.json` (for example a `python3 -c` one-liner), so the doc doesn't copy the value. The recipe still runs from the checkout or a worktree and never touches the checkout's own config.
15. **Harness.** `build_repo_from_scratch()` in `tests/harness.py` removes `dashboard.eur_per_usd` from the config it copies, next to the other pops, and handles a missing `dashboard` block. Every browser test that needs a rate writes the key into its own temp repo's config before it starts the server. Every test that asserts dollars without a rate depends on no key being set.
16. **Unit tests.** In `tests/test_dashboard_board.py`: a Done (`merged`) job with `pr-tour/tour-<pr>.html` gets `tour` set to its path; an archived job with one gets it in the archive view; a job whose tour file is for another PR gets `None`; and `pr` set to `true`, `"7"`, `7.0`, `0` and `-3`, each with a matching-looking file, gets `None`. In `tests/test_dashboard_server.py`: the rate function on a missing key, `0.92`, `1` (int), `true`, `0`, `-1`, `"0.92"`, NaN and infinity. Also a server test that `GET /board.json` and `GET /board.json?view=archive` carry `eur_per_usd` from a temp config and carry `null` with the key missing or the config not JSON.
17. **Source-text tests.** In `tests/test_dashboard.py`, `test_every_pulsing_class_stops_under_reduced_motion` matches only `pulse` and still requires `.chip.stage-run`. `test_chip_classes_for_every_verdict` no longer expects `.chip.wait`. Add an assertion that `breathe` is absent from the CSS.
18. **Browser tests**, one per Done-when item 2, 3, 4 and 6 to 13 of the step. Existing browser tests are updated to the new text (`Issue #`, `PR Tour`, the bare token figure, `tokens` in the header, the new drawer time format). Currency tests write their own key and clear or block storage as they need. The drawer-times test writes `started`/`ended` as ISO strings with the test machine's own UTC offset for 24 December 2026 15:04:05 and 16:07:08. No test pins a value that depends on the machine's colour scheme, timezone or locale.
19. **CHANGELOG.** Under `## Unreleased` in `CHANGELOG.md`, add entries that link issue #502 (the PR number does not exist during the build). The entries cover the link names and order, the tour link on the card, `tokens` in the header and the bare card figure, the drawer's date format, the one working pulse, and the currency toggle with `dashboard.eur_per_usd` (dollars without it). Add an Upgrading line saying that adding `dashboard.eur_per_usd` to `factory/config.json` turns on euro, and that nothing changes without it.
20. **DESIGN.md.** In `docs/dashboard/DESIGN.md`, Chip section: the Pending line says dashed means not started and never moves. The Running line covers a working gate or reviewer chip too. The Motion line says the pulse stops under `prefers-reduced-motion` and that breathe is gone. Add a one-line note near the top that `mockup.html` is step 12's record and predates step 14a.
21. **Epic bookkeeping.** In `docs/dashboard/PLAN.md`, set the 14a row's Status to `done <YYYY-MM-DD>` (the build date), with the rest of the row unchanged. In `docs/dashboard/DEVLOG.md`, append `## <YYYY-MM-DD>: Step 14a, card links, one working pulse and a currency toggle`, in the style of the step 14 entry: what was built and any call the builder made. Both files are in `docs/dashboard/`.
22. **Owner follow-ups named in the PR.** The PR description must say that the owner adds `eur_per_usd` to the `dashboard` block of the protected `factory/config.json` after the merge, and retakes `docs/assets/dashboard.png`.

## Files
- factory/dashboard/board.js
- factory/dashboard/drawer.js
- factory/dashboard/load.js
- factory/dashboard/main.js
- factory/dashboard/dashboard.css
- factory/dashboard.html
- factory/lib/board.py
- factory/lib/dashboard_server.py
- templates/config.json
- factory/project.md
- tests/fixtures/dashboard-jobs/010-merged/pr-tour/tour-10.html
- tests/harness.py
- tests/test_dashboard.py
- tests/test_dashboard_board.py
- tests/test_dashboard_server.py
- tests/test_dashboard_browser.py
- tests/test_dashboard_browser_board.py
- tests/test_dashboard_browser_drawer.py
- tests/test_dashboard_browser_archive.py
- CHANGELOG.md
- docs/dashboard/DESIGN.md
- docs/dashboard/PLAN.md
- docs/dashboard/DEVLOG.md
- README.md
- templates/README.md

## Docs brief
### README.md
- Dashboard paragraph (the long one about cards, near the `board.json` sentence): the link row now reads `Issue #<n>`, `PR #<n>`, `PR Tour`, then the PR status chip, in that order, on the card and in the drawer. `PR Tour` shows on any card whose job has a pr-tour file for its PR, Done and archived cards included, and opens the tour in a new tab. Replace "after the PR link" for the status chip with "after the links".
- Same paragraph, tokens: the card shows the bare figure (`870`, `12.3k`, `1.2M`) with the four counts in its tooltip. The top bar's total ends with `<n> tokens`, such as `1.2M tokens`, and reads `0 tokens` when no listed job has a count. A job synced with no transcript shows `0`. Remove every `tok` example.
- Same paragraph, drawer times: Started and Ended read `DD/MM/YYYY HH:MM:SS`, in local time on a 24-hour clock, whatever the browser's language, such as `24/12/2026 09:05:07`.
- Same paragraph, running chips: a gate or reviewer chip whose stage is running has a solid blue border and pulses like the builder badge. A dashed chip means not started and never moves. Under reduced motion the pulse stops.
- After the theme paragraph, a short paragraph on the currency toggle: a button just before the theme toggle shows `€` or `$`, the currency on screen, and its screen-reader name says which one it switches to (`Switch to dollars` / `Switch to euro`). It converts the card costs, the drawer header's cost and the top bar's total, which still says `API-equivalent`. The rate is `dashboard.eur_per_usd`. Euro shows until the owner chooses, and the browser remembers the choice. With storage blocked, a click lasts until reload. Without the key, or with a value that isn't a number above 0, the page shows dollars and no button. `job.json`, `job summary` and the reports stay in dollars. The server reads the key on each refresh, so an edit shows without a restart.
- Configuration table: add a row for `dashboard.eur_per_usd` with default `0.92`: euros per US dollar for the dashboard's currency toggle. A missing key shows dollars and no toggle. `tests/test_config_readme.py` needs this row.

### templates/README.md
- Item 18 (`dashboard`): add a bullet saying `eur_per_usd` is the euros per US dollar that the dashboard uses to show costs in euro, with a toggle back to dollars. Leave it out, or set something that isn't a number above 0, and the dashboard shows dollars with no toggle. Costs in `job.json` and the reports stay in dollars.

## Acceptance criteria
1. [build] A unit test runs `board()` on a temp jobs folder and gets `tour` = `jobs/<id>/pr-tour/tour-<pr>.html` for a merged job with that file (board view) and for an archived one (archive view), and `None` for a wrong-PR file and for `pr` values `true`, `"7"`, `7.0`, `0`, `-3`. Verify: `python3 tests/run.py tests/test_dashboard_board.py`
2. [build] Server tests show `GET /board.json` and `?view=archive` carry `eur_per_usd` from the temp config and `null` with the key missing, set to `true`, `0`, `-1`, a string, NaN or infinity, or with a config that is not JSON. Verify: `python3 tests/run.py tests/test_dashboard_server.py`
3. [build] A browser test reads `Issue #`, `PR #`, `PR Tour` and the status chip, in that order, on a card and in its drawer. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py tests/test_dashboard_browser_drawer.py`
4. [build] A browser test finds the `PR Tour` link on a card with a tour file, on the board (a Done card included) and in the archive, and none on a card without one. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py tests/test_dashboard_browser_archive.py`
5. [build] A browser test reads a card's token figure with no ` tok` and the header total ending `tokens`. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
6. [build] The page makes no tour lookup. Verify: `grep -rcE 'HEAD|findTour' factory/dashboard/` prints `:0` for every file.
7. [build] With a rate written to the temp config, a browser test reads totals ending `€<sum × rate> API-equivalent · 1.2M tokens`, then `$<sum>` after a click on the toggle, and still `$` after a reload. Each time, the card's cost and the drawer header's cost are in the same currency. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
8. [build] A browser test with `localStorage` blocked reads euro, and `$` after a click. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
9. [build] A browser test reads the toggle's `aria-label` as `Switch to dollars` before a click and `Switch to euro` after. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
10. [build] With no `eur_per_usd` in the temp config, a browser test finds the toggle hidden and dollar costs on the card, in the drawer header and in the totals. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
11. [build] A browser test finds the `stage-run` class on a working reviewer chip and a working gate chip, no `stage-run` on a pending chip whose stage is not running, and `animation-name: none` on the working chips under emulated reduced motion. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
12. [build] A browser test writes a job with `started`/`ended` at 15:04:05 and 16:07:08 on 24 December 2026 in the machine's own timezone, and reads `24/12/2026 15:04:05` and `24/12/2026 16:07:08` in `#d-times`, with no `AM` or `PM`. Verify: `python3 tests/run.py tests/test_dashboard_browser_drawer.py`
13. [build] The drawer formats times without the locale. Verify: `grep -c toLocale factory/dashboard/drawer.js` prints `0`.
14. [build] A browser test finds no sideways scroll (`scrollWidth <= clientWidth`) on a narrow card with all four link items. Verify: `python3 tests/run.py tests/test_dashboard_browser_board.py`
15. [build] The breathe animation and the wait chip rule are gone. Verify: `grep -c breathe factory/dashboard/dashboard.css` prints `0`, and `grep -c 'chip.wait' factory/dashboard/dashboard.css` prints `0`.
16. [build] The source-text tests follow the new pulse rule. Verify: `python3 tests/run.py tests/test_dashboard.py`
17. [build] The harness drops the owner's rate. Verify: `grep -n eur_per_usd tests/harness.py` shows the pop in `build_repo_from_scratch`.
18. [build] The template ships the rate. Verify: `python3 -c "import json;print(json.load(open('templates/config.json'))['dashboard']['eur_per_usd'])"` prints `0.92`.
19. [build] The fixture board has a tour and the recipe sets a rate. Verify: `tests/fixtures/dashboard-jobs/010-merged/pr-tour/tour-10.html` exists. Running the recipe in `factory/project.md` as written prints a URL, `curl -s <url-base>/board.json` shows a non-null `eur_per_usd` and a `tour` on `010-merged`, and the checkout's `factory/config.json` is unchanged (`git status --short factory/config.json` prints nothing).
20. [build] `CHANGELOG.md` names the link order, the tour link on the card, `tokens`, the drawer date format, the one working pulse and the currency toggle with `dashboard.eur_per_usd`. Verify: `grep -n -e eur_per_usd -e 'PR Tour' -e 'DD/MM/YYYY' CHANGELOG.md`
21. [build] `docs/dashboard/DESIGN.md` says dashed means not started, a working chip pulses, breathe is gone, and `mockup.html` predates 14a. Verify: `grep -n -i -e breathe -e 14a docs/dashboard/DESIGN.md` shows the new lines and no remaining "it breathes" rule.
22. [build] The epic is updated. Verify: the 14a row of `docs/dashboard/PLAN.md` ends `| done <date> |`, and `docs/dashboard/DEVLOG.md` ends with a `## <date>: Step 14a, …` entry.
23. [build] `board.py` still loads without a config. Verify: `python3 tests/run.py tests/test_dashboard_board.py tests/test_repo_lib_layers.py` passes, and `grep -n "^from\|^import" factory/lib/board.py` shows no `config`.
24. [prose] `README.md` describes the link order with `PR Tour`, the bare token figure and `tokens` total, the `DD/MM/YYYY HH:MM:SS` drawer times, the working-chip pulse, and the currency toggle, and the Configuration table has a `dashboard.eur_per_usd` row with `0.92`. Verify: `grep -n -e 'PR Tour' -e eur_per_usd -e 'DD/MM/YYYY' README.md`, and `python3 tests/run.py tests/test_config_readme.py` passes. `grep -c '[0-9] tok' README.md` prints `0`.
25. [prose] `templates/README.md` item 18 describes `eur_per_usd` and the dollars fallback. Verify: `grep -n eur_per_usd templates/README.md`

## Out of scope
- Adding `eur_per_usd` to this repo's `factory/config.json`: it is protected. The owner adds it after the merge, and the PR names it.
- Retaking `docs/assets/dashboard.png` (the owner's) and editing `docs/dashboard/mockup.html` (step 12's record).
- A preflight check for `dashboard.eur_per_usd`, any change to `factory/bin/dashboard` or its docstring, a live exchange rate, other currencies, or converting anything in `job summary`, `job.json` or the reports.
- Changing the archive card's `ended` date, the status line's time, or the tooltip numbers' `toLocaleString('en-US')` in `tokenSpan`.
- Removing the server's `do_HEAD` or the tour-page sandbox header: they belong to the server, not the page's lookup.
- A new JS module or a `manifest.json` change.
- Restyling the chips beyond swapping `wait` for `stage-run`, or changing the resolver chip.
- Possible follow-up: a preflight warning for a bad `dashboard.eur_per_usd` value could be a later step. It is not part of this job.

## Assumptions
- `board.json` always carries `eur_per_usd`, as `null` when unusable. That is simpler for the page than a missing key, and the page also treats a missing key as no rate.
- The server reads the config on each `GET /board.json`, not once at start. So the owner's post-merge edit shows without a restart, the cost is one small file read per poll, and `bind` and `factory/bin/dashboard` stay unchanged.
- The toggle shows the currency on screen and is named for the one it switches to (`Switch to dollars` / `Switch to euro`). This mirrors the theme toggle, whose moon shows in dark and switches to light.
- The storage key is `factory-currency` with values `eur` / `usd`, next to the theme's `factory-theme`.
- The currency code lives in `board.js` and `main.js` rather than a new module, so there is no manifest change and no new file to install.
- The tour path uses the folder name, which step 8b makes equal to the job id, because that is the path the static server serves.
- The fixture tour goes on `010-merged` (PR 10), a Done job. That shows the step's point that the tour appears in Done.
- The PLAN status reads `done <date>` without the PR number, because the PR doesn't exist during the build. The approver or the owner can add `(#n)` as in earlier rows.
- The working chip's tooltip stays `<reviewer>: pending`, which already differs from a bad chip's verdict text, as the step's "differs by colour and tooltip" asks.
