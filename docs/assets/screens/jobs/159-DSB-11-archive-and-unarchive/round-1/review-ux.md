VERDICT: PASS

## Summary
- Served the fixture board from a temp copy, following the steps in `factory/project.md`. The dashboard picks its own port from the project path, so it ran on 8841, not 6691. Drove it with `agent-browser` at 1280px and 360px.
- Archive round trip works. Clicking `Archive 010-merged` removed the card on the next poll, the header went from `Archive (0)` to `Archive (1)`, and the footer dropped from $33.00 to $28.00. The link led to `/archived-jobs`, which showed the card with `ended 1/1/2026`, the footer at `$5.00` and a `Board` link back.
- Keyboard works. Tab order in the archive is `Board`, then the card, then `Unarchive 010-merged`. The button has a visible focus ring, Space unarchives and the drawer stays closed. Clicking a card's title still opens the drawer, with the right `#d-title`.
- Failure state works. With a stub `bin/job` that exits 1, the status line turned red and showed the escaped `<b>nope</b>`. It stayed there through later polls and the card stayed put. The empty archive shows `Archived` with the `—` marker.
- At 360px both views fit with no horizontal scroll (`scrollWidth` 360), and the archive shows one card per row.

## Findings
None.

## Notes
- Keyboard users lose focus after an archive or unarchive. When the next poll removes the card, focus falls back to `<body>`, so archiving several Done cards means tabbing back down from the header each time. A later step could move focus to the next card or to the column.
- Nothing changes between the click and the next poll (up to about 2s). The button shows no pending state, so the owner may click again.
- `#status` is not an `aria-live` region, so screen reader users don't hear a failed request. That was already true before this change, but this change makes the status line carry action errors.
- At 360px the header link wraps onto two lines (`Archive` / `(0)`). Adding `white-space: nowrap` on `.view-link` would keep it on one line.
- The archive page keeps the document title `Software Factory`. A distinct title such as `Archived · Software Factory` would help the owner tell the tabs apart.
- The archive and unarchive icons differ only by a small dash versus an arrow. The `title` tooltip and the view they appear in make the difference clear enough.
