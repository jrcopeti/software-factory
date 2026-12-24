VERDICT: CHANGES

## Summary
- The CSS rewrite, the header markup, `viewSwitch()`, `markOpen()` and the board.js tweaks are small and correct. Every colour goes through tokens and the old `.meta` / `#view-link` code is fully gone.
- The tests were changed the way the spec said, with new browser tests for the states, the font, the icon buttons and the open card. No existing test was weakened.
- PLAN row 14, the DEVLOG entry and the DESIGN.md top bar bullet are done. The commits are one-line Conventional Commits.
- One blocking finding: README.md still says the version shows "under the logo". The new top bar makes that false.

## Findings
1. [prose] README.md:42 "The installed version from `factory/installed.json` shows under the logo". The redesigned `.brand` is now a row (`display: flex; align-items: center`), so the version sits beside the logo with the repo name after it. `factory/conventions.md` (Public prose) says "The prose-writer fixes each claim the branch diff makes false, even when the brief doesn't name it." Fix: say the version shows beside the logo, followed by the repo name. Check the same paragraph's "a file's coloured dot" too, now that a file's tone is drawn as a dot, square, diamond or hollow ring.

## Judgement calls
- possible Repeated Switches: factory/dashboard/drawer.js:15 `const STATES = ['live', 'approved', 'needs-human', 'needs-info']`. This repeats the four-state list that dashboard.css spells out again in `.card.live, .drawer[data-state="live"] { --g1: ... }` and the gradient-border selector, so a fifth gradient state means editing both files. It's acceptable as it stands. A shared `data-state` on the card itself would let CSS own the list, but that's more than this step needs.

## Notes
- `markOpen()` leaves `data-state` on `.drawer` after close (it returns early when no card is found). That's harmless because the drawer is hidden and the next open sets the state again. It matches the comment.
- `.note { font-size: 13px }` and `.branch { font-size: 11px }` are the only text sizes left as raw px rather than tokens. Both are at least 11px, so they pass the new scan.
- The two `docs(...)` commits sit on a `feat/` branch. `factory/conventions.md` says the type matches the branch type, but earlier dashboard steps (for example #486) did the same, so I haven't raised it.
