Closes #434

## Summary

The page side of archiving. The server (step 10) is untouched.

```text
main.js  view = location.pathname === '/archived-jobs' ? archive : board
  poll()        board.json  |  board.json?view=archive
    render()    board: 7 columns       archive: one "Archived" grid (end date on each card)
    viewLink    "Archive (<n>)" -> archived-jobs  |  "Board" -> dashboard.html
  act(kind, id) POST archive/<id> | unarchive/<id>
                2xx: nothing else, the next poll redraws
                error: server message, escaped, kept on the status line until the next request
drawer.js       click / Enter / Space inside a card's button opens no drawer
```

- Done cards get an `Archive <id>` button. Archive cards get an `Unarchive <id>` button and show their end date.
- The archive is a wrapping grid: one card per row at 360px, several at 1280px.
- Footer totals count the drawn view's jobs.
- No new file under `factory/dashboard/`, so `manifest.json` is unchanged.

```diff
 factory/dashboard/
 ├── board.js      # card buttons, Archived section
 ├── main.js       # view switch, header link, request status line
 ├── drawer.js     # buttons open no drawer
 └── dashboard.css # archive grid, phone layout
+tests/test_dashboard_browser_archive.py
```

## Evidence

- **Before:** no archive control on the page.
  **After:** `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser tests.test_dashboard_browser_board tests.test_dashboard_browser_drawer tests.test_dashboard_browser_archive tests.test_repo_layout` ran 93 tests, OK (builder's run, round 3).

```text
click "Archive 010-merged"  -> card leaves the board, job.json gains `archived`
                            -> board footer cost drops by $5.00, header reads "Archive (1)"
open /archived-jobs         -> card with end date, footer shows $5.00
click "Unarchive 010-merged"-> back in Done, `archived` gone
server answers 409 "<b>nope</b>" -> status line has class error, text escaped, still there after more polls
```

## Merge Danger

**Door:** two-way

**Blast Radius:** dashboard page only

The change is front-end only and reverts cleanly. Archiving itself still goes through the step 10 endpoints and `job archive`. The board layout is unchanged.

## Follow-up

- Proposed, not in this PR: serve the page at `/` too, so a bare URL opens the board and the archive's back link could point there. Today `/` is the static directory listing, so the back link goes to `/dashboard.html`.
