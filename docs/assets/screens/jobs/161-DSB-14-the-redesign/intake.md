DECISION: ACCEPT
RISK: medium
SURFACES: ui
RESCOPED: no
TYPE: feat

## Summary
- Step 14 of the dashboard epic: the page takes the look that `DESIGN.md` and `mockup.html` describe, in both themes.
- Steps 1 to 13 are done (light mode merged in #486), and the font file this step bundles is already in `docs/dashboard/fonts/`.
- The step's Tasks and Done when are clear and fit one pull request: the work is styling, markup and test updates, with no change in server or job behaviour.
- Rated medium risk with the `ui` surface: it touches every dashboard file and several CSS tests, but nothing on the trust boundary.

## Scope
Build step 14 as the plan states it, following `docs/dashboard/DESIGN.md` (the "Step 14" items in "What steps 13 and 14 take from here") and `docs/dashboard/mockup.html`:

- **Tokens and font:** add the type, spacing and shape variables from DESIGN.md. Copy `docs/dashboard/fonts/dm-sans-latin.woff2` and `OFL.txt` to `factory/dashboard/dm-sans-latin.woff2` and `factory/dashboard/dm-sans-OFL.txt` (no subfolder), add both to `manifest.json`, and load the font with one `@font-face` rule. The page still makes no request outside its own server. No text is smaller than 11px.
- **Top bar:** the logo and version, the Board / Archive view switch (class `views`, with the archived count), then on the right the view's totals, the status line and the theme toggle. The totals move here from the footer, and the footer keeps the three commands.
- **Columns:** trays with a heading row (name, subtitle in `--faint`, count as a pill), no arrows between columns, at least 376px wide, and the board still scrolls sideways with seven columns. One column on a window 640px wide or less.
- **Card:** the base card, the gradient state border and glow for `live`, `approved`, `needs-human` and `needs-info`, the `done` and `rejected` looks (no opacity; muted title, struck-through rejected title), the `open` class for the card shown in the drawer, flags as pills, and the focus ring. Every state is also told apart by something other than colour (a dot, a flag, a hint line, a strike-through or the archive button), as the Card table says.
- **Chips:** the round label goes to 40px, the gate chip stays 38px, the pending / PASS / CHANGES / FAIL / unreadable / running looks, and resolver chips are drawn in lower case. A round's eight chips still fit one line in the narrowest column. The PR status chip is a pill that does not grow, in the words and colours DESIGN.md gives, the same on the card and in the drawer.
- **Icon buttons:** 32px circles with inline SVG icons (archive, unarchive, close, sun and moon), 28px in a card's top row and 44px on a phone. A card's button takes `icon-btn` beside `card-act`. Each button has an `aria-label` that matches its `title`. The drawer's `×` becomes the close icon.
- **Drawer:** same shape and behaviour. It gets the new styles, the 2px state line along its top edge that repeats the open card's gradient, the tone shapes on file rows (dot, square, diamond, ring), the open file as a `--btn` pill, and the phone file strip as it works today.
- **Archive:** the one Archived tray with the card grid DESIGN.md specifies (one card per row at 360px, equal-height rows), a dash when empty, and the status line naming a running request and showing a failed one in `--human` with the square dot.
- **Motion:** the pulse and the breathe still stop under `prefers-reduced-motion`.
- **Class names** that the browser tests and the step 11 archive use stay as they are.
- **Tests:** update the CSS assertions in `tests/test_dashboard.py` that the new layout makes false (the 360px column pins become 376px, the 38px round label becomes 40px), and keep one test per rule the layout still promises: the column minimum, the phone layout, the chip rows and reduced motion. The dashboard browser tests, the seven-reviewer test included, pass in both themes.
- **Docs:** the `README.md` text about the dashboard's look, written through the spec's Docs brief.

Left out: retaking `docs/assets/dashboard.png`, which the plan leaves to the owner after the merge. Also left out: any change to the server, `board.json` or how the drawer opens, closes and refreshes.

## Why
This is a planned epic step. Its design was approved in step 12 (#484) and its colour tokens landed in step 13 (#486). `docs/dashboard/DESIGN.md` already sets every measurement, class name and state rule, so the spec writer has no open design questions. The tests this step must change are already known: `tests/test_dashboard.py` pins `minmax(360px, 1fr)`, `min-width: 360px` and the 38px round label, and the reduced-motion and phone-layout tests stay. The plan asks for each dashboard step to run with no other job in flight, because they all change the same few files.

## Questions
