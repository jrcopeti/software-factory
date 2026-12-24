DECISION: ACCEPT
RISK: medium
SURFACES: ui
RESCOPED: no
TYPE: feat

## Summary
- Accepted step 14a of the dashboard epic as written: card links, a tour link from the server, a shorter token figure, one pulse for working chips, a currency toggle, and day-first drawer times.
- The work stays inside the dashboard: its page files, `board.py`, `dashboard_server.py`, the fixtures, the tests and the docs the plan lists.
- Rated medium risk with the ui surface. Nothing touches auth, merging or the trust boundary.
- The job will stop at `needs-human`, because `factory/lib/*` and `factory/project.md` are on `escalate_paths`. After the merge the owner adds `dashboard.eur_per_usd` to the protected `factory/config.json`.

## Scope
Build every task and Done when item of `docs/dashboard/PLAN.md` step 14a, under the plan's Decisions:

- **Links**: the card and the drawer show `Issue #<n>`, `PR #<n>`, `PR Tour`, then the PR status chip, in that order. The link row wraps on a narrow card with no sideways scroll.
- **Tour from the board**: each card in `board.json` carries a `tour` path when `pr` is a positive integer and `pr-tour/tour-<pr>.html` exists in the job folder. This holds in any stage, Done and archived included. Otherwise there is no path. The card and the drawer link it on the board and in the archive. `findTour`, `tours` and the `HEAD` request leave the page.
- **Tokens**: the card's figure drops ` tok` (`12.3k`, tooltip unchanged). The header total reads `… tokens`. This replaces the `1.2M tok` that the Tokens decision names.
- **One working look**: a running gate or reviewer chip takes the builder badge's look (solid `--active`, the `pulse` animation). A dashed chip means not started and never moves. `breathe` and `.chip.wait` are deleted. Reduced motion still stops the pulse. The card's top dot stays.
- **Rate**: `dashboard_server.py` reads `dashboard.eur_per_usd`, and `board.json` carries it only when it is a finite number above 0 and not a boolean. `board.py` still reads no config. `templates/config.json` ships `0.92`.
- **Currency toggle**: a header button beside the theme toggle shows `€` or `$` and is named for the currency it switches to. The choice is kept in `localStorage`. The default is euro, and with storage blocked the choice lasts until reload. The toggle converts the card cost, the drawer header cost and the header total, which keeps `API-equivalent`. With no rate the page shows dollars and no button. `job.json` and the reports stay in dollars.
- **Drawer times**: Started and Ended read `DD/MM/YYYY HH:MM:SS`, in local time on a 24-hour clock. They are built from the date's parts, with no `toLocale` call. The archive card's ended date is unchanged.
- **Fixtures, tests and docs**: everything the step's Tasks 8 and 9 and the 14a rows of "Docs to update" name. That includes `tests/harness.py` stripping `dashboard.eur_per_usd` from the config it copies.

Left out: adding the key to this repo's `factory/config.json` (protected, so it is the owner's job after the merge) and retaking `docs/assets/dashboard.png`.

## Why
The issue matches step 14a of `docs/dashboard/PLAN.md` word for word. The plan sizes each step as one PR, and every change stays in the dashboard. The code matches the step's starting point. `factory/dashboard/load.js` still has `findTour` with a `HEAD` fetch. `drawer.js` still formats times with `toLocaleString`. `dashboard.css` still has `breathe` and `.chip.wait`. `board.js` `tok()` still appends ` tok`. `dashboard_server.py` already reads `config.json` itself, so reading the rate there fits the "board.py needs no config" decision. None of the project's reject rules applies.

## Questions
