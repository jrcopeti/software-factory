DECISION: ACCEPT
RISK: medium
SURFACES: ui
RESCOPED: no
TYPE: feat

## Summary
- Accepted as written: this is step 13 of the dashboard plan, and the design it builds from (step 12, `docs/dashboard/DESIGN.md`) is merged.
- The change covers the colour tokens for both themes, following the system setting, a header toggle remembered in `localStorage`, the logo on the light background, and browser tests.
- Rated medium risk because it touches the shared stylesheet, the page and its script, and adds browser tests. Nothing in it is security-sensitive.
- Surface is `ui`: every page of the dashboard changes colour.

## Scope
Build exactly the step's Tasks and Done when in `docs/dashboard/PLAN.md`, step 13:

- **Tokens:** `factory/dashboard/dashboard.css` defines every colour variable in DESIGN.md's two token tables, using those names and values: the 14 that exist today and the new ones (`--btn`, `--btn-text`, `--scrim`, `--glow` and the twelve `--grad-*` hues). There is a dark block and a light block. The dark set is the default. After the two token blocks, no rule holds a literal colour of its own. Today one does: the drawer scrim's `rgba(...)` must use `--scrim`. Rules may still use `var(...)`, `color-mix(...)` built from variables, and keywords like `transparent` and `currentColor`. The spec should say which keywords count as allowed.
- **Theme:** with no stored choice, the page uses the light set when `prefers-color-scheme: light` and the dark set otherwise. A toggle button in the header switches the theme and stores the choice in `localStorage`. On the next load the stored choice wins over the system setting, and it is applied before first paint, so the page never flashes the other theme. The toggle has an accessible name that says what it does (DESIGN.md: "Switch to light theme" and its dark twin). It works from the keyboard. It is there on both the board and `/archived-jobs`.
- **Logo:** dark keeps `mix-blend-mode: lighten`. Light uses `filter: invert(1)` with `mix-blend-mode: multiply`, as DESIGN.md's Logo section says. No new image.
- **Tests:** browser tests check that under a light system setting the page background is DESIGN.md's light `--bg`, that the toggle switches it, and that the choice is still there after a reload (one click from light, reload, still dark). A source test fails on a literal colour value outside the two token blocks, and fails when a `color: #fff` line is added to a rule.
- **Docs:** the `README.md` row from the plan's Docs to update table describes light mode and the toggle.

Left out, as the plan assigns it to step 14: the new layout, type, spacing and shape tokens, the font file, the component restyle, the 40px logo size, and the `views`/`icon-btn` classes. This step changes colours and the logo blend only, plus the one toggle button.

## Why
DESIGN.md gives the exact dark and light values, the logo rule, and says step 13 takes "the colour tokens, both sets, and the logo rule". So no decision is left open for the author. The current `dashboard.css` already routes almost every colour through the variables at its top. The one literal is the scrim's `rgba(5, 6, 10, .55)`, which makes the "no colour outside the tokens" rule a small change. The files involved (`factory/dashboard.html`, `factory/dashboard/*`, tests, `README.md`) are not on `escalate_paths` and break none of the project's reject rules.
