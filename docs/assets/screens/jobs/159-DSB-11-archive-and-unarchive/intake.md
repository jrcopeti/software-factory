DECISION: ACCEPT
RISK: medium
SURFACES: ui, security
RESCOPED: no
TYPE: feat

## Summary
- Accepted step 11 of the dashboard epic as written: archive and unarchive buttons on the page, the `/archived-jobs` view and the links between the two views.
- The server side it needs (step 10, #477) is merged: the two views of `board.json`, `POST /archive/<job>`, `POST /unarchive/<job>` and the `Origin` check.
- Risk is medium because the change touches the shared board, drawer and poll code. Surfaces are ui and security because the page now sends requests that change a job and shows the server's error text.
- No rescope. The `README.md` row in the plan's Docs table is part of this step.

## Scope
Build what the plan's step 11 says, page side only:

- **Archive button**: only cards in the Done column show an archive icon button, and it has an accessible name (for example "Archive <job id>"). Clicking it, or pressing Enter or Space on it, sends `POST /archive/<job id>` and never opens the drawer. On success the board redraws from the next `board.json`. On a failed request (403, 404, 409, 500 or a network error) the status line shows the server's message, escaped as text.
- **Archive view**: at `/archived-jobs` the page asks for `board.json?view=archive` and draws one Archived section in place of the columns. The section is a wrapping grid of the same cards, newest first in the server's order. Each card shows its end date and an unarchive icon button with an accessible name, which sends `POST /unarchive/<job id>` and behaves like the archive button. Clicking a card opens the drawer as it does on the board.
- **Links and totals**: the board's header shows a link to `/archived-jobs` with the count of archived jobs from `board.json`, and the archive's header shows a link back to `/`. The footer shows the totals of the view on screen, which come from the server.
- **Layout**: at a 360px wide window the archive shows one card per row with no sideways scroll.
- **Tests**: browser tests on the fixture jobs. A test archives a Done card, sees it leave the board and the footer total drop by its cost, finds it at `/archived-jobs`, unarchives it and finds it in Done again. Other tests cover: the button shows only on Done cards, both buttons work from the keyboard, a button click opens no drawer, and the 360px layout. Each test runs on a temp copy of the fixtures, never on `factory/jobs/`.
- **Docs**: the `README.md` row the plan gives step 11 (the archive button and the `/archived-jobs` view).

Left out: any server, `board.py` or `job` command change (step 10 owns them), a confirm dialog, bulk archive from the page, and the styling of the redesign (steps 12 to 14).

## Why
Step 10's job (#477) is merged, so the endpoints and views this step calls exist on `origin/main`, and the plan's Decisions fix the behaviour: the same page serves both views, totals count what is on screen, and the server writes only through `job`. Today `factory/dashboard/board.js` already marks Done cards (`job.column === 'Done'`), `factory/dashboard/drawer.js` opens the drawer from a document-wide click listener (so a button inside a card must not trigger it), and `factory/dashboard/main.js` owns the status line where errors go. That makes this a small page-only change that fits in one pull request.
