# Archive and unarchive on the dashboard page

> Issue #434: DSB-11-Archive and unarchive on the page

## Summary
- This is the page side of dashboard epic step 11. Done cards get an archive button, `/archived-jobs` shows the archived jobs as a grid of cards with an unarchive button, and the header links the two views.
- Step 10 (#477) already built everything on the server: `board.json?view=archive`, `POST /archive/<id>`, `POST /unarchive/<id>`, the `Origin` check and the `archived` count. This job changes no server, `board.py` or `job` code.
- The changes stay inside the existing modules (`board.js`, `main.js`, `drawer.js`, `dashboard.css`, `dashboard.html`). No new page file, so `manifest.json` stays as it is.
- A new browser test file covers the round trip, the footer total, keyboard use, the "a button opens no drawer" rule, the failure message and the 360px layout.
- Docs: the step 11 row of `README.md` (through the prose-writer), plus the plan row and a devlog entry.

## Context
- **Page:** `factory/dashboard.html` holds the header (`#version`, `#repo`, `#status`), `#banner`, `main#board`, the footer `#totals` and the drawer. It loads `dashboard/main.js` as a module. Every URL in it is relative (`dashboard/...`, `board.json`, `jobs/<id>/...`), so it works the same at `/dashboard.html` and at `/archived-jobs`.
- **Poll:** `factory/dashboard/main.js` `poll()` fetches `board.json` with `fetchText` (`factory/dashboard/load.js`) every `POLL_MS` (a chain of `setTimeout`s, never two at once). It stores `board.jobs` in the exported `jobs`, calls `render(board)` and refreshes an open drawer. It also owns the status line: it shows `board.problems` (escaped with `esc`) in error style, otherwise `jobs/ · <time>`, and a fetch error's message in error style.
- **Board:** `factory/dashboard/board.js` `card(job)` builds the card HTML: an `<article class="card ..." data-job="<id>" tabindex="0">`, with `done = job.column === 'Done'` already worked out. `render(board)` draws `board.columns` into `#board`, the problems into `#banner` (skipped when the HTML is unchanged, through `lastRender`), and the footer `#totals` as `<running> running · $<sum of job.cost> API-equivalent · <tok(board.tokens)>`. All of it is counted over `board.jobs`, which is the view's own job list. `esc`, `$` and `tok` live here.
- **Drawer:** `factory/dashboard/drawer.js` opens the drawer from a document-wide `click` listener (`e.target.closest('[data-job]')`, skipping links) and a `keydown` listener (Enter or Space on a `[data-job]` element). With a `<button>` inside the card, both listeners would open the drawer as they stand today. The drawer finds a card in `jobs` from `main.js`, and `job/<id>.json` (`board.job_files`) serves an archived job too.
- **Server (step 10, read only here):** `factory/lib/dashboard_server.py`. `GET /board.json` returns the board view without archived jobs. `GET /board.json?view=archive` returns only archived jobs, `jobs` newest `ended` first, with the Done column in that order. Both carry `archived` (the count of archived jobs) and `tokens` (the view's token sum). `GET /archived-jobs` serves `dashboard.html`. `GET /` is the static directory listing, not the page: the page's own URL is `/dashboard.html`, the one `factory/bin/dashboard` prints. `POST /archive/<id>` and `POST /unarchive/<id>` answer 200 with `{"id","archived","kept"}`, or with `{"error": "<message>"}` and 403 (wrong `Origin`), 404, 409 (the `job: ` refusal text) or 500. The server checks that `Origin` is exactly `http://127.0.0.1:<port>`, which a same-origin `fetch` POST from the page sends.
- **Fixtures:** `tests/fixtures/dashboard-jobs/` has two Done jobs, `010-merged` (cost 5.0, with tokens) and `011-rejected` (cost 5.5, no tokens). Neither is archived.
- **Browser tests:** `tests/test_dashboard_browser_board.py` and `tests/test_dashboard_browser.py` are the pattern. An `Env` (`tests/harness.py`) temp repo already holds `factory/bin/*` and `factory/lib`. The test copies `factory/dashboard.html`, `factory/dashboard/` and the fixtures into it, starts `factory/bin/dashboard` on the temp repo, and drives `agent-browser` (`open`, `eval`, `click`, `set viewport`, `wait_for` polling). Under ADR 12 (`docs/adr/0012-tests-are-grouped-by-what-they-run.md`), a new browser test file is named `tests/test_dashboard_browser_<topic>.py`.
- **Styles:** `factory/dashboard/dashboard.css`. `.board` is a 7-column grid of `minmax(360px, 1fr)` with `overflow-x: auto`. Under `@media (max-width: 640px)` it becomes one column, and `.col` and `.card` lose their minimum width. Colours come from the `:root` variables, which `factory/project.md` (UI) names as the page's only tokens.
- **Plan:** `docs/dashboard/PLAN.md` step row `DSB | 11` (Status `todo`), and its Docs-to-update row `11 | README.md | The archive button and the /archived-jobs view.`. The devlog is `docs/dashboard/DEVLOG.md`.
- **README:** `README.md` describes the dashboard in the paragraphs after `factory/bin/dashboard` (around lines 42 to 45). The last of them covers `job archive` and `job unarchive` from the command line.

## Requirements
1. **View:** the page picks its view from `location.pathname`. At `/archived-jobs` it is the archive view and polls `board.json?view=archive`. Anywhere else it is the board view and polls `board.json`, as today. The poll timing, the no-overlap chain and the drawer refresh do not change.
2. **Archive button:** in the board view, every card whose `column` is `Done`, and no other card, holds a `<button type="button">` showing an archive icon (an inline SVG or glyph marked `aria-hidden="true"`, no icon library, no new file). Its `aria-label` and `title` are `Archive <job id>`. Activating it, by click or by Enter or Space on the focused button, sends `fetch('archive/<encodeURIComponent(id)>', { method: 'POST' })` (relative URL, same origin, no body).
3. **Unarchive button:** in the archive view, every card holds a `<button type="button">` showing an unarchive icon, with `aria-label` and `title` set to `Unarchive <job id>`. It sends `POST unarchive/<id>` the same way. Archive-view cards show no archive button.
4. **No drawer from a button:** a click, Enter or Space on either button never opens the drawer. `drawer.js`'s click and keydown listeners ignore events whose target is inside a `button` within a card. A click anywhere else on a card, and Enter or Space on the focused card, still open the drawer in both views.
5. **After a request:** on a 2xx answer the page sends no other request of its own. The card leaves its view when the next poll's `board.json` is drawn. On any other answer the status line shows, in its error style, the `error` string from the JSON body. If the body has none, it shows `HTTP <status>`, and on a network error the error's `message`. The text goes in escaped (`esc` or `textContent`), never as HTML. The message stays on the status line through later polls until the next archive or unarchive request starts, and then it is cleared. While it shows, the poll's normal `jobs/ · <time>` line does not replace it. A fetch error of the poll itself still shows as today.
6. **Archive section:** in the archive view, `#board` holds one section headed `Archived`, with the count of its cards, in place of the seven columns. It holds the same `card()` HTML for every job in `board.jobs`, in the server's order. Each card also shows its end date (`new Date(job.ended).toLocaleDateString()`) and nothing when `ended` is missing. The cards sit in a wrapping grid (CSS grid with `auto-fill` or `auto-fit` tracks), and on an empty archive the section shows the existing empty marker (`<div class="empty">—</div>`). The `lastRender` skip and the banner work as in the board view.
7. **Header links:** the header has one view link, drawn by `main.js` from each poll. In the board view it reads `Archive (<board.archived>)` and points at `archived-jobs`. In the archive view it reads `Board` and points at `dashboard.html`. It is a plain `<a>` (no `target`), so it works by keyboard and does not open the drawer.
8. **Footer:** `#totals` keeps its format and is counted over the drawn view's `board.jobs` and `board.tokens`. On the board that means the board's jobs, in the archive the archived jobs. No new total is computed.
9. **Layout:** at a 360px wide viewport the archive view shows one card per row, and the page has no horizontal scroll (`document.documentElement.scrollWidth <= window.innerWidth`). At 1280px the archive grid shows more than one card per row once it has two cards. The board view's layout is unchanged. Use only the existing `:root` colour variables.
10. **Tests:** add `tests/test_dashboard_browser_archive.py`, built like `tests/test_dashboard_browser_board.py`. It fails with the same `agent-browser` missing message, runs on an `Env` temp repo with the fixtures copied in (never `factory/jobs/`), and stops only the server it started. It covers each `[build]` criterion below that names it.
11. **Plan and devlog:** in `docs/dashboard/PLAN.md` set the Status of the `DSB | 11` row to `done <date> (#<pr>)` and change nothing else in the plan. Append one dated entry for step 11 at the end of `docs/dashboard/DEVLOG.md`, covering the button, the view switch, the status-line rule, the no-drawer rule, the layout and the tests.
12. **README:** the `README.md` change in the Docs brief (written by the prose-writer, not the builder).

## Files
- factory/dashboard.html
- factory/dashboard/board.js
- factory/dashboard/main.js
- factory/dashboard/drawer.js
- factory/dashboard/dashboard.css
- tests/test_dashboard_browser_archive.py
- docs/dashboard/PLAN.md
- docs/dashboard/DEVLOG.md
- README.md

## Docs brief
### README.md
- In the dashboard paragraphs after `factory/bin/dashboard` (next to the existing `job archive` / `job unarchive` paragraph), add the page side of the archive in plain prose.
- State: each card in the Done column has an archive button, named `Archive <job id>` for screen readers. Clicking it, or pressing Enter or Space on it, archives the job through the dashboard server, which runs `job archive`. The card leaves the board on the next refresh, about two seconds later, and the footer totals drop with it.
- State: the header links to the archive at `/archived-jobs` and shows how many jobs are archived. The archive lists the archived jobs newest first as a grid of the same cards, each with the date it ended and an unarchive button. Unarchiving works like `job unarchive`: the job goes back to the Done column and is marked as kept, so auto-archive leaves it alone. The archive links back to the board.
- State: clicking an archived card opens its drawer as on the board, and the archive's footer totals count only the archived jobs.
- State: if a request fails, the status line in the header shows the server's message until the next archive or unarchive click.
- Keep the existing sentence that the footer counts "the jobs on the board". Say that the archive's footer counts the archived jobs.
- No owner's name, no machine names, no brain content. No semicolon joining two sentences.

## Acceptance criteria
1. [build] Archiving a fixture Done card by click removes it from the board and its `job.json` gains `archived`. The card then shows at `/archived-jobs`, and clicking its unarchive button puts it back in the Done column with `archived` gone. Verify: `python3 -m unittest tests.test_dashboard_browser_archive` (a test that clicks `Archive 010-merged`, waits for it to leave `[data-job]` cards on the board, opens `/archived-jobs`, finds the card, clicks `Unarchive 010-merged`, opens the board and finds it in the Done column).
2. [build] In the board view only Done-column cards (`010-merged`, `011-rejected`) have a button named `Archive <id>`, and every other fixture card has none. Verify: `python3 -m unittest tests.test_dashboard_browser_archive` (a test that collects the `aria-label` of every button inside `[data-job]` cards, keyed by card id).
3. [build] After archiving `010-merged` the board's footer cost total drops by exactly $5.00, and the archive view's footer shows `$5.00`. Verify: `python3 -m unittest tests.test_dashboard_browser_archive` (a test that reads `#totals` before and after).
4. [build] The buttons work from the keyboard. Focusing `Archive <id>` and pressing Enter archives the job, and focusing `Unarchive <id>` and pressing Space unarchives it. In both cases the drawer stays closed (`document.body` has no `open` class). Verify: `python3 -m unittest tests.test_dashboard_browser_archive`.
5. [build] A mouse click on an archive or unarchive button opens no drawer, while a click on the card's title text still opens the drawer, in both views. Verify: `python3 -m unittest tests.test_dashboard_browser_archive`.
6. [build] When the request fails, the status line shows the server's message escaped and keeps it through the following polls. The test replaces the temp repo's `factory/bin/job` with a script that writes `job: <b>nope</b>` to stderr and exits 1, so the server answers 409. Verify: `python3 -m unittest tests.test_dashboard_browser_archive` (a test that clicks the button, then checks `#status` has class `error`, its `textContent` contains `<b>nope</b>` and it holds no `b` element, still so after more than one poll interval, and the card is still on the board).
7. [build] The header link reads `Archive (0)` on the fixture board, then `Archive (1)` after one archive, and leads to `/archived-jobs`. There the link reads `Board` and leads back to the page at `/dashboard.html`. Verify: `python3 -m unittest tests.test_dashboard_browser_archive`.
8. [build] At a 360px wide viewport, with both Done jobs archived, the archive view shows its cards one per row (each card's `getBoundingClientRect().top` differs and its width fits the viewport), and `document.documentElement.scrollWidth <= window.innerWidth`. Verify: `python3 -m unittest tests.test_dashboard_browser_archive` (using `agent-browser set viewport 360 800`).
9. [build] Each archived card shows its end date. Clicking an archived card opens the drawer with that job's title in `#d-title`. Verify: `python3 -m unittest tests.test_dashboard_browser_archive`.
10. [build] The existing browser and source tests still pass with the new markup. Verify: `python3 -m unittest tests.test_dashboard tests.test_dashboard_browser tests.test_dashboard_browser_board tests.test_dashboard_browser_drawer`.
11. [build] The plan row is marked and the devlog has the entry. Verify: `grep -n "^| DSB | 11 " docs/dashboard/PLAN.md` ends in `done <date> (#<pr>)`, and `tail -n 30 docs/dashboard/DEVLOG.md` shows a dated step 11 entry.
12. [prose] `README.md` describes the archive button on Done cards, the `/archived-jobs` view with its end dates and unarchive button, the header link with the archived count, the per-view footer totals and the status-line message on failure. Verify: `grep -n "archived-jobs" README.md` finds the new text, and reading it shows each fact in the Docs brief.

## Out of scope
- Any change to `factory/lib/dashboard_server.py`, `factory/lib/board.py`, `factory/bin/job`, `factory/bin/dashboard` or the endpoints. Step 10 owns them, including serving the page at `/`.
- A confirm dialog, an undo toast, bulk archive or "archive all" from the page.
- Showing a 2xx answer's `archived`/`kept` fields, or redrawing right after the POST with a second fetch. The next poll redraws.
- The redesign: new colours, tokens, icons from a library, light mode (steps 12 to 14).
- A new JavaScript or CSS file under `factory/dashboard/`, or a `manifest.json` or `tests/dashboard_page.py` change.
- `docs/threat-model.md`, `GLOSSARY.md`, `CHANGELOG.md` and `factory/project.md`. The plan gives step 11 only the `README.md` row, and step 10 already documented the server's write path.
- Any change to `factory/config.json` or other protected paths.
- Retaking `docs/assets/dashboard.png` (the owner does that after step 14).

## Assumptions
- **The archive links back to `dashboard.html`, not `/`.** Intake says "a link back to `/`", but `GET /` on the dashboard server is the static directory listing, and changing the server is out of scope. `/dashboard.html` is the board's real URL, the one the server prints.
- **The view comes from `location.pathname === '/archived-jobs'`.** That is the one path the server maps to the archive view of the same page.
- **The failure message stays until the next archive or unarchive request.** A 2-second poll would otherwise wipe it before anyone (or a test) could read it. That is the smallest rule that makes "shows its message in the status line" observable.
- **The footer keeps its client-side sum over `board.jobs`.** The server's view already picks which jobs are listed and sends `tokens` per view. Summing cost over that list is "the totals of the view" and needs no server change.
- **End date uses `toLocaleDateString()`.** The drawer already shows full local times, and the plan asks the card for an end date only.
- **Header link wording `Archive (<n>)` / `Board`.** The plan fixes the link and the count, not the words. Step 14 may restyle it.
- **The failure test uses a stub `factory/bin/job` in the temp repo.** It is the only deterministic way to get a 409 from the real server for a Done card without racing the poll.
- **Proposed follow-up (not this job):** serve the page at `/` too, so a bare URL opens the board, and the archive's back link could point there.
