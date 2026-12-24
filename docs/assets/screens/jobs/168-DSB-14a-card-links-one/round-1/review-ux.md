VERDICT: PASS

## Summary
- I built the fixture board with the `factory/project.md` recipe, including the new rate line. The checkout's `factory/config.json` stayed unchanged. I served the board on port 6781 and used it in `agent-browser` at 1280px and 360px.
- Links read `Issue #`, `PR #`, `PR Tour` on the card and in the drawer. `PR Tour` shows on the Done card 010-merged, opens in a new tab and loads (200). Cards without a tour file have no `PR Tour` link.
- The euro/dollar toggle works with a mouse and with Enter, and keeps focus. Its name changes between `Switch to dollars` and `Switch to euro`. Card, drawer header and totals change together, including with the drawer open. With the key removed, the page shows dollars and no button on the next poll, without a restart, even with `eur` stored.
- A working gate chip and a working reviewer chip get `stage-run` and pulse. A pending chip whose stage isn't running stays dashed and still. Under reduced motion the pulse stops. Drawer times read `01/01/2026 01:00:00`, with no AM or PM.
- At 360px nothing scrolls sideways and no link row overflows. The toggle sits before the theme toggle.

## Findings
None.

## Notes
- No fixture has a working gate or reviewer chip. To see one, I changed only the temp copy: I removed a review file from 006-review and added a gate-stage job. A fixture for this would let later reviewers see the pulse without editing anything. This is not blocking.
- The currency button starts `hidden` and appears after the first poll, so the header shifts once on load when a rate is set. This is minor, and it matches how the totals fill in.
- The archive fixture is empty, so I saw the archive's toggle and totals but no archived card. The archive browser tests cover the archive tour link.
