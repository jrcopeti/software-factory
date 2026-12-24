VERDICT: CHANGES

## Summary
- The build covers requirements 1 to 26: bundled font, the third token block, the 11px floor, the top bar with the view switch, trays, gradient cards, `.card.open`, chips, icon buttons, the drawer state line and the archive grid.
- The source and browser tests named in requirements 24 and 25 are all there, and both themes run where the spec asks for it.
- The PLAN row, DEVLOG entry and DESIGN.md top bar bullet are done.
- The README rewrite meets the `[prose]` criterion, but one existing sentence is now false: the version no longer shows under the logo.

## Findings
1. [prose] README.md:42 "**Top bar:** in order, the logo with the version beside it and the repo name, then the view switch": README still says "The installed version from `factory/installed.json` shows under the logo". This round's diff drops the old `.brand { flex-direction: column }` and puts `#version` beside the logo in a row (`factory/dashboard/dashboard.css:115`), so the sentence is wrong now. Change "under the logo" to "beside the logo" and leave the rest of the sentence as it is.

## Notes
- `.card.open { border-color: var(--muted) }` comes before the state-border rules at the same specificity, so state cards keep their gradient and only plain cards get the muted border, as requirement 10 asks.
- `.chip.pr-status.bad` (Conflict) gets the tint with a transparent border, while a round's `.chip.bad` stays outlined with no fill. That matches requirements 12 and 14 and keeps the existing `chip pr-status bad` pin.
- `.card { transition: none }` under reduced motion goes beyond what the spec asked, but it is harmless and fits requirement 20.
- `markOpen()` leaves `data-state` on the drawer after it closes. This can't be seen while the drawer is hidden, and the next open sets it again.
- The `.branch` rule uses a literal `font-size: 11px` and not `var(--text-xs)`. It passes the 11px floor, so I am only noting it.
- I did not do acceptance criterion 16 (the side-by-side check against the mockup). The builder reports doing it.
