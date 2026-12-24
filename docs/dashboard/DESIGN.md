# Dashboard design

How the dashboard looks from step 13 on: the tokens, the rules for each part, and the layout. The
picture is `mockup.html` in this folder, a static page with both themes. Step 13 puts the tokens in
`factory/dashboard/dashboard.css`, and step 14 builds the layout and the parts.

`mockup.html` is step 12's record and predates step 14a, so its links, token figures and chips differ from the page.

## Direction

Agreed with the owner on 2026-12-22, from two reference designs and three rounds of options.

- **Surfaces:** neutral charcoal in dark, with no blue tint. Warm stone and off-white in light.
- **Shapes:** soft rounded panels, a card inside a tray, and pills for buttons and flags.
- **Type:** DM Sans for the interface, the system monospace for ids, chips and figures.
- **Gradient borders:** a card's state shows as a left-to-right sweep of three hues on its border.
- **Chips:** today's tinted chips stay, a little rounder.
- **Layout:** a top bar with a Board and Archive switch and columns as trays. The drawer keeps
  today's shape: it slides over the board, with the file list down its left side.

## Colour tokens

Every variable `factory/dashboard/dashboard.css` defines today keeps its name. `--mono` is the same
in both themes and is listed under Type.

| Variable | Dark | Light | Used for |
|---|---|---|---|
| `--bg` | `#141414` | `#e8e6df` | the page |
| `--panel` | `#1b1b1b` | `#f0eee8` | a column tray, the drawer, the view switch |
| `--card` | `#232323` | `#faf9f5` | a card, a summary box, inline code |
| `--card-hover` | `#2b2b2b` | `#f3f1ea` | a card under the pointer or open in the drawer |
| `--line` | `#363636` | `#d2cfc4` | every hairline border and divider |
| `--text` | `#f3f2ee` | `#16150f` | titles and body text |
| `--muted` | `#b0afa9` | `#504e45` | ids, meta, hints, a done card's title |
| `--faint` | `#989791` | `#605e54` | column subtitles, round labels, a pending chip |
| `--active` | `#74b4ff` | `#1c4fb8` | links, the running dot, a running chip, the focus ring |
| `--pass` | `#63dd8d` | `#2c6410` | PASS, Mergeable, MERGE IT, the status dot |
| `--changes` | `#ffb05c` | `#9a4208` | CHANGES, medium risk, rejected |
| `--human` | `#ff8088` | `#ad221b` | FAIL, Conflict, your call, high risk, errors, the Owner heading |
| `--info` | `#ecd35a` | `#665300` | asked author |
| `--merged` | `#cdaeff` | `#6236bd` | Merged, the Done and Archived headings |

New variables:

| Variable | Dark | Light | Used for |
|---|---|---|---|
| `--btn` | `#f3f2ee` | `#16150f` | the selected view, the open file in the drawer |
| `--btn-text` | `#141414` | `#faf9f5` | text on `--btn` |
| `--scrim` | `rgba(0, 0, 0, .6)` | `rgba(22, 21, 15, .35)` | over the board, behind the open drawer |
| `--glow` | `55%` | `35%` | how strong the glow under an Owner or asked-author card is |
| `--grad-live-1` | `#22d3ee` | `#0ea5e9` | a running job: first hue of the border |
| `--grad-live-2` | `#4f8dff` | `#3b6cf6` | a running job: middle hue of the border |
| `--grad-live-3` | `#8b6cff` | `#8b5cf6` | a running job: last hue of the border |
| `--grad-approved-1` | `#19d3a2` | `#0fa878` | MERGE IT: first hue of the border |
| `--grad-approved-2` | `#4ade80` | `#4fbf26` | MERGE IT: middle hue of the border |
| `--grad-approved-3` | `#c6f04d` | `#a6d61c` | MERGE IT: last hue of the border |
| `--grad-human-1` | `#ff3d6e` | `#e5334b` | your call: first hue of the border |
| `--grad-human-2` | `#ff5fa2` | `#ec4899` | your call: middle hue of the border |
| `--grad-human-3` | `#ff9a4d` | `#f97316` | your call: last hue of the border |
| `--grad-info-1` | `#fff06a` | `#d9a700` | asked author: first hue of the border |
| `--grad-info-2` | `#ffc53d` | `#f0b000` | asked author: middle hue of the border |
| `--grad-info-3` | `#ff8a3d` | `#f2762e` | asked author: last hue of the border |

The dark set is the default. The light set applies when the system asks for light, or when the
header toggle stored a choice (step 13).

## Contrast

Each text and status colour against each surface it can sit on, as a WCAG contrast ratio. The last
column is the colour on its own tint: a chip, a flag or a verdict badge, where the background is
`--tint` of the colour mixed into `--card` or `--panel`, whichever gives the lower ratio. Every
figure is at least 4.5.

**Dark**, lowest 4.8:

| Colour | Value | on `--bg` | on `--panel` | on `--card` | on `--card-hover` | on its tint |
|---|---|---|---|---|---|---|
| `--text` | `#f3f2ee` | 16.4 | 15.4 | 14.0 | 12.6 | n/a |
| `--muted` | `#b0afa9` | 8.4 | 7.8 | 7.1 | 6.4 | n/a |
| `--faint` | `#989791` | 6.3 | 5.9 | 5.4 | 4.8 | n/a |
| `--active` | `#74b4ff` | 8.5 | 8.0 | 7.3 | 6.6 | 5.4 |
| `--pass` | `#63dd8d` | 10.8 | 10.1 | 9.2 | 8.3 | 6.6 |
| `--changes` | `#ffb05c` | 10.2 | 9.5 | 8.7 | 7.8 | 6.3 |
| `--human` | `#ff8088` | 7.6 | 7.1 | 6.5 | 5.9 | 5.0 |
| `--info` | `#ecd35a` | 12.3 | 11.5 | 10.5 | 9.5 | 7.2 |
| `--merged` | `#cdaeff` | 9.7 | 9.1 | 8.3 | 7.5 | 6.0 |
| `--btn-text` on `--btn` | `#141414` on `#f3f2ee` | 16.4 | | | | |

**Light**, lowest 4.6:

| Colour | Value | on `--bg` | on `--panel` | on `--card` | on `--card-hover` | on its tint |
|---|---|---|---|---|---|---|
| `--text` | `#16150f` | 14.6 | 15.8 | 17.4 | 16.2 | n/a |
| `--muted` | `#504e45` | 6.7 | 7.2 | 7.9 | 7.4 | n/a |
| `--faint` | `#605e54` | 5.2 | 5.6 | 6.2 | 5.8 | n/a |
| `--active` | `#1c4fb8` | 5.9 | 6.3 | 7.0 | 6.5 | 5.0 |
| `--pass` | `#2c6410` | 5.7 | 6.2 | 6.8 | 6.3 | 5.0 |
| `--changes` | `#9a4208` | 5.3 | 5.7 | 6.3 | 5.9 | 4.6 |
| `--human` | `#ad221b` | 5.6 | 6.0 | 6.6 | 6.1 | 4.7 |
| `--info` | `#665300` | 6.0 | 6.5 | 7.1 | 6.6 | 5.2 |
| `--merged` | `#6236bd` | 6.0 | 6.5 | 7.2 | 6.7 | 5.2 |
| `--btn-text` on `--btn` | `#faf9f5` on `#16150f` | 17.4 | | | | |

The gradient hues and `--line` are borders, not text, so they are not in the table. No state is
told by a border alone: see Card.

## Type

| Variable | Value | Used for |
|---|---|---|
| `--sans` | `"DM Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif` | the interface |
| `--mono` | `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` | ids, links, chips, meta, code |
| `--text-xs` | `11px` | chips, meta, flags, hints, group names |
| `--text-sm` | `12px` | ids, the status line, totals, file names, inline code |
| `--text-md` | `14px` | body text, a card's title, column headings |
| `--text-lg` | `16px` | the drawer's title, a document `h2` |
| `--text-xl` | `20px` | a document `h1` |

- **Font file:** DM Sans is bundled, not fetched. `docs/dashboard/fonts/dm-sans-latin.woff2` is the
  variable Latin file (weights 400 to 700, 62 kB) with its licence, `OFL.txt`. Step 14 copies them
  to `factory/dashboard/dm-sans-latin.woff2` and `factory/dashboard/dm-sans-OFL.txt`, with no
  subfolder, because a test lists that folder's entries against `manifest.json`. It adds both to
  `manifest.json` and loads the font with one `@font-face` rule. The page still makes no request
  outside its own server.
- **Weights:** 400 for text, 500 for a card's title and the view switch, 600 for headings and flags.
- **Nothing is smaller than `--text-xs`.** Today's 10px and 10.5px text goes up to 11px.
- **Line height:** 1.5 for the interface, 1.35 for a card's title, 1.65 for a document.

## Spacing and shape

| Variable | Value | Used for |
|---|---|---|
| `--space-1` | `4px` | inside a chip row |
| `--space-2` | `8px` | between small parts in a row |
| `--space-3` | `12px` | card padding, the gap between columns |
| `--space-4` | `16px` | the drawer header's padding on a phone |
| `--space-5` | `20px` | the page's side padding |
| `--space-6` | `24px` | the drawer's side padding |
| `--space-8` | `32px` | spare, for a wider page margin |
| `--radius-chip` | `6px` | a round chip, inline code |
| `--radius-card` | `14px` | a card, a box inside a document |
| `--radius-panel` | `18px` | a column tray, the drawer |
| `--radius-pill` | `999px` | a flag, the PR status chip, a file row, an icon button, the view switch |
| `--tint` | `15%` | how much of a status colour is mixed into its chip, flag or badge background |

On a window 640px wide or less the page's side padding drops to `--space-4`.

## Layout

- **Top bar:** the logo, the version and the repo name, the view switch (Board, and Archive with the
  count of archived jobs), then on the right the totals of the view, the status line and the theme
  toggle. The repo name stays after the version, so an owner with several projects' dashboards
  open tells them apart. The switch's links are `#view-board` and `#view-archive`, and the view on
  screen is marked with `aria-current="page"`. The totals move here from the footer: on the board
  `<n> running`, and in the archive `<n> archived`, the number of archived jobs, each with the
  view's cost and tokens. The footer keeps the three commands.
- **Columns:** each column is a tray: `--panel`, a `--line` border, `--radius-panel`. Its heading
  row holds the name, the subtitle in `--faint` and the count as a pill. The arrows between columns
  go. A column is at least 376px wide, up from 360px, which pays for the tray's padding, and the
  board still scrolls sideways. Step 14 updates the three tests that pin 360px.
- **Drawer:** the shape does not change. It slides in from the right over the board,
  `min(920px, 100vw)` wide and full height, on `--panel`, with `--scrim` over the board behind it.
  The header stays put, the file list is a 208px column on the left that scrolls on its own, and the
  document scrolls beside it. A job with many rounds only makes the file list longer.
- **Drawer state line:** a 2px line across the drawer's top edge. It is `--line`, or the gradient of
  the open job when its card has one, with a faint wash of the first hue under the header.
- **Drawer files:** a row per file: a shape for its tone (a dot for good, a square for a warning, a
  diamond for a stop, a hollow ring for none), then the name in `--mono`. The open file is a
  `--btn` pill with `--btn-text`. Group names are small upper-case labels in `--faint`.
- **Archive:** `/archived-jobs`, the same page with one tray, Archived, and its count. The tray
  holds a grid of cards, 10px apart: `repeat(auto-fill, minmax(min(354px, 100%), 1fr))`. 354px is
  a card's width inside a 376px column, so eight chips fit one line here too. At 320px they wrap.
  One card per row at 360px, and the cards of a row are the same height.
- **Archived card:** the Done card, with the unarchive button in place of the archive button and
  the end date last in the meta row (`ended 22 Dec`, class `ended`). It keeps its links, its PR
  status chip, its rounds and its resolver rows.
- **Empty archive:** the tray stays and shows a dash, as an empty column does.
- **Archive requests:** the status line names a request while it runs
  (`unarchive 152-DSB-6-one-pr-status…`). A failed one shows its error in `--human` with the
  square dot, until the next request starts.
- **Phone, 640px or less:** one column, and the totals wrap under the switch. The drawer covers
  the page, and its files become one strip above the document that scrolls sideways, each name
  with its round in front (`R2 checks.md`), as today.

## Card

- **Base:** `--card`, a 1.5px `--line` border, `--radius-card`. Under the pointer it takes
  `--card-hover`. There is no lift and no opacity change.
- **State border:** a card in one of four states swaps its border for a gradient that runs left to
  right through that state's three hues, with a faint wash of the first hue in its top left corner.

  | State | Class | Border | Glow | Also told by |
  |---|---|---|---|---|
  | Running | `live` | `--grad-live-*` | none | the pulsing dot, named "running" |
  | Approved | `approved` | `--grad-approved-*` | yes | the `MERGE IT` flag, the hint line |
  | Needs the owner | `needs-human` | `--grad-human-*` | yes | the `your call` flag, the hint line |
  | Needs info | `needs-info` | `--grad-info-*` | yes | the `asked author` flag |
  | Done | `done` | `--line` | none | title in `--muted`, the archive button |
  | Rejected | `rejected` | `--line` | none | the `rejected` flag, the title struck through |

- **Glow:** `0 10px 30px -18px` of the middle hue at `--glow`. A running card has none, so the
  cards that wait on the owner stand out.
- **Open card:** the card whose job the drawer shows takes `--card-hover`, and a card with no state
  border takes a `--muted` border. Its border does not get thicker. The drawer's top line repeats
  the open card's gradient.
- **Done card:** the title and links are `--muted`. Today's `opacity: .72` goes: it takes the text
  under 4.5 to 1.
- **Flag:** a pill, `--text-xs`, weight 600, upper case, in its status colour on that colour's tint.
- **Focus:** a 2px `--active` outline, 2px away, on a card, a file row, a link in the view switch
  and an icon button.

## Chip

- **Shape:** `--radius-chip`, `--text-xs` in `--mono`, padding `2px 3px`, 3px apart. Chips grow to
  fill the row and never shrink, as today. The gate chip is 38px wide.
- **Round label:** 40px wide, up from 38px, so `Res 10` still fits at 11px. Step 14 updates the
  test that pins 38px.
- **Fit:** eight chips, the gate and seven reviewers, fit one line in a 376px column with about
  29px spare: the row needs 297px of the 326px inside a card. The browser test asks for 16px.
- **Pending:** a dashed `--faint` border and `--faint` text. Dashed means not started, and it never moves.
- **PASS, CHANGES, FAIL:** `--pass`, `--changes` or `--human` text on that colour's tint, no border.
- **Unreadable report:** a solid `--human` border and `--human` text, no fill.
- **Running stage or resolver:** a solid `--active` border and `--active` text, pulsing. That covers the builder and
  prose badges, a resolver chip, and a gate or reviewer chip whose stage is working, which takes the badge's class.
- **Resolver chip:** drawn in lower case like every other chip, with `text-transform: lowercase` on
  the chip of a resolver row: `resolved 1a2b3c4` on the PASS tint, `resolve: blocked` with the red
  outline. The board's label and the chip's tooltip keep the report's own line.
- **Motion:** the pulse stops under `prefers-reduced-motion`. Step 14a removed the breathe, so the pulse is the one
  working look.

## PR status chip

- **Shape:** always a pill (`--radius-pill`, padding `2px 9px`) that does not grow, so it can't be
  read as a round chip.
- **Words and colours:** `Draft`, `Open` and `Closed` are `--muted` text with a `--line` border.
  `Mergeable` is `--pass` on its tint, `Conflict` is `--human` on its tint, and `Merged` is
  `--merged` on its tint. The word carries the status.
- **Place:** after the PR link, on the card and in the drawer's header, the same chip in both.

## Icon button

- **Shape:** a 32px circle with a `--line` border, a 16px line icon drawn with `currentColor` at a
  1.4 stroke, in `--muted`. Under the pointer the icon is `--text`, the border `--muted` and the
  fill `--card-hover`.
- **Sizes:** 28px in a card's top row, 44px on a window 640px wide or less.
- **Name:** each has an `aria-label` and the same text as its `title`. A card's button is named
  with the job's id, as the page names it today: "Archive 158-DSB-9-auto-archive",
  "Unarchive 152-DSB-6-one-pr-status". The others: "Close", "Switch to light theme".
- **Icons:** inline SVG, never an emoji or a text glyph. The drawer's `×` becomes the close icon.
  The four icons are in `mockup.html`: archive, unarchive, close, and the sun and moon of the toggle.

## Logo

`docs/assets/logo.png` and the copy inside `factory/dashboard.html` are white letters on black. No
second image is needed.

- **Dark:** as today, `mix-blend-mode: lighten`, so the black drops out.
- **Light:** `filter: invert(1)` turns it into black letters on white, and `mix-blend-mode: multiply`
  drops the white out, so the letters sit on `--bg`.
- **Size:** 40px high.

## What steps 13 and 14 take from here

- **Step 13:** the colour tokens, both sets, and the logo rule. `--card-hover` and the rest keep
  their names, so no rule needs renaming.
- **Step 14:** the type, spacing and shape tokens, the font file, the layout and every part above.
  The class names in `mockup.html` are the page's own (`card`, `live`, `approved`, `needs-human`,
  `needs-info`, `done`, `rejected`, `chip`, `pr-status`, `flag`, `col`, `col-head`, `drawer`, `scrim`,
  `files`, `file`), so the browser
  tests keep finding them. The archive keeps the names step 11 gave it: `board archive`,
  `archived` on the tray, `archive-grid`, `card-act` on a card's button and `ended`. New ones:
  `views` for the switch, `icon-btn`, which a card's button takes beside `card-act`, and `open`
  for the open card.
- **Behaviour does not change.** The drawer opens, closes and refreshes as it does today. Only its
  look changes.
