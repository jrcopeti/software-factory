VERDICT: PASS

## Summary
- Served the fixture board from a temp copy, following the steps in `factory/project.md`. The dashboard picks its own port, so it ran on 8536, not 6691. Drove it with `agent-browser` at desktop width and at 360px.
- Round 1 had no findings. The two round 2 changes that touch the UX work. Clicking `Archive 010-merged` shows `archive 010-merged…` on the status line right away, in neutral style. On the next poll the card leaves, the link reads `Archive (1)` and the footer drops to $28.00.
- Error clearing works. With a `bin/job` that exits 1, `Unarchive 010-merged` turned the status line red with the escaped `<b>nope</b>`, and it stayed red through later polls. After restoring `bin/job`, pressing Enter on the focused button cleared the error at once (`unarchive 010-merged…`). The card then left the archive, and the drawer stayed closed.
- At 360px the header wraps as whole items. `Archive (0)` and the repo sit on one line and the status goes on the next. Each item is one line high and the page doesn't scroll sideways.

## Findings
None.

## Notes
- These round 1 notes still apply and are still optional: focus falls to `<body>` once the poll removes an archived card, `#status` is not an `aria-live` region, and the archive page keeps the document title `Software Factory`.
- The pending line `archive 010-merged…` covers most of round 1's "no pending state" note. The button itself still accepts a second click while the request runs.
