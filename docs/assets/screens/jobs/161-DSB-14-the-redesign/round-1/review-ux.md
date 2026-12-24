VERDICT: PASS

## Summary
- Served the fixture board with the `factory/project.md` recipe from a temp folder and used it with agent-browser at 1280x800 and 360px, in dark and in light. The server picks its own port from the folder path (8372 here), not the job's port 6711.
- The board, the Owner and Done columns, an open drawer (`008-approved` in dark, `009-needs-human` in light), archiving `010-merged`, the archive view, unarchiving and the empty archive all work with no dead ends.
- The Board / Archive switch updates its count (0, then 1), marks the current view with `aria-current="page"`, and links each way. The archive totals read `1 archived · $5.00 API-equivalent · 1.2M tok`.
- Keyboard use works. Tab goes Board, Archive, theme toggle, then the cards, each with a 2px focus ring. Enter on a card opens the drawer and marks the card `open`, and Escape or the close button closes it and removes `open`. The icon buttons have names that match their titles.
- At 360px the page is one column with no sideways scroll (scrollWidth 360), the header wraps as whole items with the totals under the switch, and the icon buttons are 44px.

## Findings
None.

## Notes
- Until the first poll comes back, neither switch link has `aria-current`, so for a moment no view is highlighted. Putting `aria-current="page"` on `#view-board` in the markup, and letting `main.js` move it in the archive, would remove that moment. Not blocking.
- When a card opens the drawer, keyboard focus stays on the card behind the scrim. That was already so before this change and is out of scope for this step.
- The fake `gh` gave no PR status, so the PR status pill did not show on the fixture board. The browser tests cover it.
