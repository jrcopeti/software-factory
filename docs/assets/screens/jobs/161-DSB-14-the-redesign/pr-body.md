Closes #437

## Summary

The dashboard takes the look of `docs/dashboard/DESIGN.md` and the mockup, in both themes. Step 14 of 14. The server, `board.json` and the drawer's behaviour are unchanged.

```text
Top bar (factory/dashboard.html, main.js)
├── logo (40px) · version · repo name
├── views: #view-board | #view-archive (count)     # replaces #view-link
└── right: #totals · #status · #theme-toggle       # totals moved up from the footer

Board (dashboard.css, board.js)
├── 7 columns as trays, min 376px, no › arrows
└── Card: gradient border per state, pill flags, PR status chips, .icon-btn, .open marker

Drawer (drawer.js)
└── state line on top, shaped file dots (dot / square / diamond / ring), icon close button

factory/dashboard/
├── dm-sans-latin.woff2     # bundled, one @font-face, installed via manifest.json
└── dm-sans-OFL.txt
```

- In the archive, the totals read `<n> archived`.
- Nothing loads from another server, and no text is under 11px.
- Each card state keeps a marker that is not colour: the running dot, the flags, the hint line, the archive button and the struck-through title. The card the drawer shows is marked `open`.

## Evidence

- **Before:** source tests pin `360px` columns, `38px` round labels and `#view-link`; chips and flags use 10px text.
  **After:** they pin `376px` and `40px`, and the view switch is `#view-board` / `#view-archive`.
- New source checks: every px `font-size` is at least 11 (a 10px value fails it), and `dashboard.css` holds one `@font-face` with no `http`.
- New browser tests, in dark and light:
  - the seven-reviewer round fits one line;
  - the six fixture cards (`001-intake`, `008-approved`, `009-needs-human`, `002-needs-info`, `010-merged`, `011-rejected`) each show their own non-colour markers;
  - `document.fonts.check('14px "DM Sans"')` is true and every resource has the page's origin;
  - every `.icon-btn` has `aria-label` equal to `title` and holds an `svg`;
  - opening a card adds `open` and closing the drawer removes it.
- The `docs/assets/dashboard.png` screenshot is still the owner's to retake.

## Merge Danger

**Door:** two-way

**Blast Radius:** dashboard page

The change is CSS, markup and small JS edits, so a revert restores the old page. `#view-link` is gone, so anything that reads it breaks; the repo's tests were moved to the new ids. The font adds about 62 KB to the install list in `manifest.json`.
