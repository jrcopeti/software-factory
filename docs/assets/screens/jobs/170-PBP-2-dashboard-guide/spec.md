# Dashboard guide: move the README's dashboard detail to docs/dashboard.md

> Issue #506: PBP-2-Dashboard guide

## Summary
- Step PBP-2 of `docs/public-prose/PLAN.md`: a new `docs/dashboard.md` guide with six sections holds every dashboard and archive fact the root README carries today (README.md lines 42 to 52).
- In `README.md`, those paragraphs and the contributor hooks paragraph (lines 54 to 55) become one short paragraph with a link to the guide.
- The builder adds `docs/dashboard.md` to `GLOBS` in `tests/test_config_literals.py`, writes the `CHANGELOG.md` line, marks the plan row done and adds a devlog entry. It also checks each fact against the dashboard code and passes anything new with `job brief-add`.
- `docs/dashboard.md` and `README.md` are both on `prose_paths`, so the prose-writer writes them from the brief below. The builder doesn't touch them.

## Context
- **Where the facts are today.** `README.md`, under `## Quick start`: line 36 introduces the dashboard, and lines 38 to 40 are the `factory/bin/dashboard` code block. Both stay. Then come one long paragraph (line 42: port, version, poll, drawer, problems, card borders, flags, link row, PR chip, cost, tokens, top bar, footer, Build column) and five shorter ones: CLI archive (44), browser archive (46), themes (48), currency toggle (50), and DM Sans and layout (52). Lines 54 to 55 are the contributor hooks paragraph. `grep -n archive README.md` matches only lines 42, 44, 46 and 48 today.
- **The code behind the facts.**
  - Server and board: `factory/bin/dashboard`, `factory/lib/dashboard_server.py`, `factory/lib/board.py`. `COLUMNS` there names the seven columns Intake, Spec, Build (build, prose, gate), Review, Approve, Owner and Done. It also builds the card's `brain @ <commit>` line.
  - Page: `factory/dashboard.html` and `factory/dashboard/{main,board,drawer,theme,markdown}.js`. `main.js` reads the version from `installed.json`. `board.js` holds the currency code. `theme.js` and `dashboard.html` hold `Switch to light theme` and `Switch to dark theme`.
  - Styles and font: `factory/dashboard/dashboard.css`, `dm-sans-latin.woff2`, `dm-sans-OFL.txt`.
  - Archive commands: the usage text in `factory/bin/job` (lines 31 to 38) and `factory/lib/commands.py` (`cmd_archive`, `cmd_archive_all`, `cmd_archive_auto`, unarchive).
- **Config keys the guide names.** `ports`, `dashboard.pr_state_cache_seconds`, `dashboard.archive_after_days` and `dashboard.eur_per_usd`. Per `AGENTS.md`, docs name a key and never copy its value. `tests/test_config_literals.py` enforces this for every file in its `GLOBS` list (lines 43 to 54), and the module docstring (lines 1 to 9) lists the scanned files in prose. A glob that matches nothing is allowed, so adding `docs/dashboard.md` before the prose-writer creates the file still passes.
- **Link test.** `tests/test_repo_links.py` (from PBP-1) checks every relative link and `#anchor` in files on `prose_paths`. That covers the new README link and any link inside `docs/dashboard.md`, which resolves relative to `docs/`.
- **Config.** `prose_paths` in `factory/config.json` already lists `README.md` and `docs/dashboard.md` (commit a7ced3d, the owner's "Needs the owner" item for PBP-2). `CHANGELOG.md`, `tests/*` and `docs/public-prose/*` are not on it. `README.md` matches `escalate_paths`, so the PR waits for the owner's read.
- **Epic files.** The plan and devlog pair is `docs/public-prose/PLAN.md` and `docs/public-prose/DEVLOG.md`. PBP-1's row reads `done 2026-12-24 (#513)`, and its devlog entry is a dated `## 2026-12-24: PBP-1, ...` section. Follow both patterns. The "start here" pair in `AGENTS.md` (`docs/extraction/`) is a different epic and plays no part here.
- **Changelog pattern.** `CHANGELOG.md` `## Unreleased` → `### Changed`. PBP-1's entry at line 158 is the model. Recent entries link the issue when the PR number isn't known yet (for example the #502 line).

## Requirements
1. `docs/dashboard.md` exists and has these six `##` sections, in this order and with exactly these names: Starting it, The board, The drawer, Problems, The archive, Themes and font. A one-line `#` title and a short intro come before them.
2. Each dashboard and archive fact in README.md lines 42 to 52 appears in the section the Docs brief gives it, unless the builder finds that the code no longer does it. A dropped fact is listed in `build.md` with the reason.
3. The builder checks each fact against the code listed in Context. With `job brief-add`, it passes:
   - every correction, for example the Build column also holds `gate`, not only `prose`;
   - everything the code does that the paragraphs don't say. At least check the card's link row, the currency toggle (DSB-14a), the card's brain line and what each column holds.
4. The guide names config keys (`ports`, `dashboard.pr_state_cache_seconds`, `dashboard.archive_after_days`, `dashboard.eur_per_usd`) and never their values.
5. Every relative link in `docs/dashboard.md` resolves from `docs/`.
6. In `README.md`, lines 42 to 52 and the contributor hooks paragraph (lines 54 to 55) are replaced by one short paragraph on what the dashboard is, with a relative link to `docs/dashboard.md`. Line 36 and the `factory/bin/dashboard` code block stay. Nothing else in `README.md` changes.
7. `tests/test_config_literals.py` lists `"docs/dashboard.md"` in `GLOBS`. The module docstring's list of scanned files names it too.
8. `CHANGELOG.md` gets one line under `## Unreleased` → `### Changed` saying the dashboard detail moved from the README to `docs/dashboard.md`. It links issue #506 in the style of the existing issue-linked lines.
9. `docs/public-prose/PLAN.md`: only the PBP-2 row's Status cell changes, from `todo` to `done <YYYY-MM-DD> (#<pr>)`. Use `(#506)` when the PR number isn't known at build time. The description, Tasks and Done when cells stay as written.
10. `docs/public-prose/DEVLOG.md` gets one dated entry at the end, `## <YYYY-MM-DD>: PBP-2, the dashboard guide`. It records what moved, any fact dropped or corrected against the code, and what was passed with `brief-add`. Nothing in it is quoted from or names the private brain.

## Files
- `docs/dashboard.md`
- `README.md`
- `tests/test_config_literals.py`
- `CHANGELOG.md`
- `docs/public-prose/PLAN.md`
- `docs/public-prose/DEVLOG.md`

## Docs brief
### docs/dashboard.md
- New file. A `#` title (for example "The dashboard") and an intro of one or two sentences: a local web page that shows every job of the factory as a card, from intake to done, served from the repo with nothing loaded from the internet. Second person, written with the humanizer skill, no semicolons joining sentences, no paragraph longer than six source lines, and no prose line over 100 characters unless it holds a link.
- Exactly six `##` sections, in this order and with exactly these names: Starting it, The board, The drawer, Problems, The archive, Themes and font.
- Name config keys and never their values: `ports`, `dashboard.pr_state_cache_seconds`, `dashboard.archive_after_days`, `dashboard.eur_per_usd`. No port number.
- **Starting it:**
  - Run `factory/bin/dashboard` (show it in a `sh` code block). It prints the URL to open.
  - Each project gets its own port (set from `ports`), so several dashboards can run at once.
  - The installed version from `factory/installed.json` shows beside the logo, and nothing shows when there is no such file.
  - The server works out every card. About every two seconds the page fetches one `board.json` from it and draws it.
  - The footer keeps only the three `/factory` commands.
- **The board:**
  - The columns are Intake, Spec, Build, Review, Approve, Owner and Done. The Build column also shows jobs in `prose` (and in `gate`, if the builder confirms it with `brief-add`).
  - Columns are rounded trays that scroll sideways on a wide window and stack as one column on a phone.
  - Card borders and motion:
    - A card waiting on the owner or on the issue's author, and a card whose PR is ready to merge, has a coloured gradient border and a soft glow.
    - A running card has a blue-violet gradient border with no glow, and a pulsing dot.
    - A gate or reviewer chip whose stage is running has a solid blue border and pulses like the builder badge.
    - A dashed chip means not started and never moves.
    - Under reduced motion the pulse stops.
  - Each state is also named in words, so the states can be told apart without colour: the `MERGE IT`, `your call`, `asked author` and `rejected` flags, a hint line on cards that wait on the owner, and a struck-through title on a rejected job. The `approved` flag always reads `MERGE IT`.
  - The link row, on a card and in the drawer:
    - It reads `Issue #<n>`, `PR #<n>`, `PR Tour`, then the PR status chip.
    - `PR Tour` shows on any card whose job has a pr-tour file for its PR, Done and archived cards included, and opens the tour in a new tab.
    - Plus whatever the builder passes about the links via `brief-add`.
  - The PR status chip:
    - Every card that has a PR and is not in the Done column shows one chip, after the links. The drawer shows the same chip.
    - The words are `Draft`, `Open`, `Mergeable`, `Conflict`, `Merged` and `Closed`. An open draft reads `Draft` even when it conflicts.
    - When `gh` can't answer, there is no chip.
    - The server asks `gh` in the background every `dashboard.pr_state_cache_seconds`, and the board carries the last answer, so the page never waits on `gh`.
  - Cost and tokens:
    - Each card shows the job's API-equivalent cost, then the tokens its agents used as one bare figure, such as `870`, `12.3k` or `1.2M`. Hovering over the figure shows the four counts: input, output, cache write and cache read.
    - A job that finished before token counting was added shows the cost and no token figure, and adds nothing to the totals. A job synced after token counting was added that has no transcript shows `0`.
  - The top bar's totals:
    - On the right, beside the status line, it shows how many jobs are running, their total cost and their total tokens, counted over the jobs on the board.
    - The total ends with `<n> tokens`, such as `1.2M tokens`, and reads zero when no listed job has a token count.
    - On a phone a long total wraps at its spaces, so the page never scrolls sideways.
  - Any other card fact the builder passes via `brief-add` (for example the brain line).
- **The drawer:**
  - Clicking a card opens its drawer, which keeps its shape and slides over the board.
  - An open drawer asks the server for the job's file list (`job/<id>.json`) on each poll.
  - Each file's tone marker follows its first line: a dot for good, a square for a warning, a diamond for a stop, a hollow ring for none.
  - The header shows when the job started and, once it has ended, when it ended. Both are `DD/MM/YYYY HH:MM:SS` in local time on a 24-hour clock, whatever the browser's language, such as `24/12/2026 09:05:07`.
  - The header also shows the job's cost (see the currency toggle).
  - Plus the round groups and anything else the builder passes via `brief-add`.
- **Problems:**
  - A job folder whose `job.json` can't be read shows as a problem, with a red status bar and a banner line, and the other cards still draw.
  - The same goes for a `job.json` holding `NaN`, `Infinity` or a number beyond a float's range, and for a second job folder whose id an earlier folder already uses.
  - A `job.json` with a UTF-8 BOM is read normally.
  - Each of these shows as a problem line with no card:
    - a `job.json` whose fields the card can't use, such as a string `round` or a non-numeric `cost_usd`;
    - a `cost_usd` string that reads as NaN or infinity, such as `"NaN"` or `"1e999"`;
    - a `round` above 100.
  - A list or short table reads better here than one long paragraph.
- **The archive:**
  - From the command line:
    - `factory/bin/job archive <job>...`, where `<job>` is a job id, an issue number or a step name, marks merged or rejected jobs as archived.
    - `job archive --all` archives every finished job. `job archive --older-than <days>` archives those that ended more than that many whole days ago (0 or more).
    - A finished job with no ended time is left alone.
    - A job not yet merged or rejected is refused: if you name one, the command exits non-zero and changes no job.
    - A named job already archived is skipped with a line saying so. Each run ends with a count of jobs changed.
  - Unarchive and the kept mark:
    - `factory/bin/job unarchive <job>...` undoes it and marks the job as kept, so `--auto` never archives it again.
    - Archiving it by hand (by name, `--all` or `--older-than`) clears that mark.
  - Auto-archive:
    - `factory/bin/job archive --auto` archives the merged and rejected jobs that ended more than `dashboard.archive_after_days` days ago. `/factory run` runs it once at the start of each run.
    - It prints only a count line, such as `1 job archived`. With the key missing or `0` it does nothing and prints nothing.
    - Answering a question or resuming one job doesn't archive anything.
  - Each change is logged in the job's `events.jsonl`. Archiving changes no stage and moves no folder.
  - In the browser:
    - Each Done card has an archive button, named `Archive <job id>` for screen readers. Clicking it, or pressing Enter or Space on it, makes the server run `job archive` for that job.
    - The card leaves the board on the next refresh, about two seconds later, and the top bar's totals drop with it.
    - The buttons never open the drawer.
  - The Board / Archive switch:
    - It sits in the top bar. Its Archive side shows the number of archived jobs, 0 included, leads to `/archived-jobs`, and is drawn as the filled pill while that view is on screen. The switch leads back to the board.
    - That page lists the archived jobs, newest first, as a grid of the same cards. Each shows `ended` and the local date the job ended, and has an unarchive button named `Unarchive <job id>`.
    - Unarchiving works like `job unarchive`: the job goes back to Done and is marked as kept.
    - Clicking an archived card opens its drawer. The top bar counts only the archived jobs and reads `<n> archived`, with their cost and tokens.
  - Status line:
    - When a request starts, the status line drops any earlier error and shows `archive <job id>…` or `unarchive <job id>…` until the answer or the next refresh.
    - A failed request shows the server's message in red, or `HTTP <status>` when the server sent none, until the next archive or unarchive request.
- **Themes and font:**
  - Two themes, dark and light. With no choice made, the page follows the system's setting, read once on load, so a system change takes effect on the next load.
  - The theme toggle:
    - A 32px icon button at the right end of the header, after the status line, switches the theme.
    - It shows a moon in dark and a sun in light. Its screen-reader name says which theme it switches to: `Switch to light theme` or `Switch to dark theme`.
    - The browser keeps the choice in local storage, so it wins over the system setting later, and the page opens straight in that theme with no flash of the other.
    - With storage blocked, the page follows the system setting and a toggle lasts only until reload.
    - The toggle is on both the board and the archive.
  - The currency toggle:
    - A button just before the theme toggle shows `€` or `$`, the currency on screen. Its screen-reader name is `Switch to dollars` or `Switch to euro`.
    - It converts the card costs, the drawer header's cost and the top bar's total, which still says `API-equivalent`. The rate is `dashboard.eur_per_usd`.
    - Euro shows until you choose, and the browser remembers the choice. With storage blocked, a click lasts until reload.
    - Without the key, or with a value that isn't a number above 0, the page shows dollars and no button.
    - `job.json`, `job summary` and the reports stay in dollars. The server reads the key on each refresh, so an edit shows without a restart.
  - Font: the page uses the DM Sans typeface, which ships with the factory, so the page loads nothing from the internet. Its licence (SIL Open Font License) is installed beside it as `factory/dashboard/dm-sans-OFL.txt`.
- Correct or drop any of the above that the builder's `brief-add` facts correct or drop. Add each new fact they bring in the section it belongs to.

### README.md
- Section `## Quick start`. Keep line 36 ("... Watch the jobs on the dashboard:") and the `factory/bin/dashboard` code block. Replace everything from "It prints the URL to open" through the DM Sans paragraph ("... slides over the board."), and the "If you contribute to this repo itself ..." hooks paragraph, with one paragraph of at most four source lines.
- That paragraph says what the dashboard is and gives you: a local page showing every job as a card moving across the stages, with each job's cost, PR status and the owner's flags, plus the drawer with the job's reports. It ends with a relative link to the guide, such as `[docs/dashboard.md](docs/dashboard.md)`.
- Keep the word "archive" out of it or use it at most once, so `grep -c 'archive' README.md` stays below 5. Copy no config value and no port number.
- Change nothing else in `README.md`. The `## More` list, the screenshots and the section shape belong to PBP-5 and PBP-6.

## Acceptance criteria
1. [prose] `docs/dashboard.md` exists with the six `##` sections in order. Verify: `grep -n '^## ' docs/dashboard.md` prints exactly `Starting it`, `The board`, `The drawer`, `Problems`, `The archive`, `Themes and font`, in that order.
2. [prose] The guide carries the key facts. Verify: `grep -oE 'MERGE IT|asked author|--older-than|DM Sans|Switch to light theme' docs/dashboard.md | sort -u | wc -l` prints 5.
3. [prose] The guide names each config key and no value. Verify: `grep -c 'dashboard.pr_state_cache_seconds\|dashboard.archive_after_days\|dashboard.eur_per_usd' docs/dashboard.md` prints at least 3, and `python3 -m unittest tests.test_config_literals` passes from the repo root.
4. [prose] The guide covers the rest of the moved facts. Verify: `grep -cE 'your call|rejected|PR Tour|Mergeable|installed.json|board.json|DD/MM/YYYY|UTF-8 BOM|NaN|--auto|unarchive|/archived-jobs|Switch to dollars|dm-sans-OFL.txt|tokens' docs/dashboard.md` is at least 15, and each listed term appears at least once.
5. [prose] `README.md` keeps one dashboard paragraph with a link and loses the detail. Verify: `grep -c 'archive' README.md` prints less than 5, `grep -c 'docs/dashboard.md' README.md` prints at least 1, `grep -cE 'It prints the URL to open|DM Sans|Switch to light theme|core.hooksPath' README.md` prints 0, and `grep -c 'factory/bin/dashboard' README.md` prints at least 1.
6. [prose] Every relative link and anchor in the README and the guide resolves. Verify: `python3 -m unittest tests.test_repo_links` passes from the repo root.
7. [build] `tests/test_config_literals.py` scans the guide. Verify: `grep -n '"docs/dashboard.md"' tests/test_config_literals.py` prints a line inside `GLOBS`, and `grep -n 'docs/dashboard.md' tests/test_config_literals.py` also matches inside the module docstring.
8. [build] `CHANGELOG.md` has the step's line. Verify: `sed -n '/^## Unreleased/,/^## [0-9v]/p' CHANGELOG.md | grep -c 'docs/dashboard.md'` prints 1, and the line links issue #506.
9. [build] The plan row is done and its other cells are untouched. Verify: `grep -n '^| PBP | 2 |' docs/public-prose/PLAN.md` ends with `| done <date> (#<n>) |`, and `git diff origin/main -- docs/public-prose/PLAN.md` shows only that row's Status cell changed.
10. [build] The devlog has the step's entry. Verify: `grep -n '^## .*PBP-2' docs/public-prose/DEVLOG.md` prints one heading, after the PBP-1 entry, and the entry lists any dropped or corrected fact and the `brief-add` facts.
11. [build] Each fact was checked against the code. Verify: `build.md` lists the facts checked against `factory/lib/board.py`, `factory/dashboard/*.js`, `factory/bin/job` and `factory/lib/commands.py`, with any dropped fact and why. `job.json` `brief_add` holds the `docs/dashboard.md` facts the README didn't state, at least one each on the card links and the currency toggle, or `build.md` says the README text already covered them exactly.

## Out of scope
- The README's section shape, `## Contents`, the screenshot comments, the hero image and the `## More` list: PBP-5 and PBP-6. Don't add the guide to `## More` here.
- `docs/agents.md`, `tests/test_repo_agents_doc.py` and the agents guide: PBP-3.
- Any change to the dashboard itself (`factory/dashboard*`, `factory/lib/board.py`, `factory/lib/dashboard_server.py`, `factory/bin/dashboard`) or to the archive commands, even where the prose finds an oddity. Propose it in `build.md` instead.
- Editing `docs/dashboard.md` or `README.md` from the builder: the prose-writer owns them.
- Changing `factory/config.json` (protected): `docs/dashboard.md` is already on `prose_paths`.
- Adding `brew install gitleaks exiftool` to `AGENTS.md`. The plan says `AGENTS.md` already covers hook setup. Proposal for a later change: `AGENTS.md` names `core.hooksPath` but not the `gitleaks` and `exiftool` installs, so a later step could add them.
- Updating `docs/dashboard/PLAN.md`'s "Docs to update" rows, which still name `README.md` for done steps. They are history.
- New tests beyond the `GLOBS` entry, such as a section-name test for the guide. The plan doesn't ask for one.

## Assumptions
- The guide's six `##` headings use the plan's names exactly ("Starting it", "The board", ...). This keeps the done-when check and future anchors stable.
- The intro, the footer, the column layout and the drawer's slide go where the brief places them (Starting it, The board, The drawer). The plan's section list doesn't name them, and every fact needs a home.
- The currency toggle sits under Themes and font, since it is a header toggle beside the theme button. The plan names no section for it.
- The changelog line links issue #506, not the PR, because the PR number isn't known at build time. Recent issue-linked lines (#502) do the same.
- The plan row reads `done <date> (#506)` when the PR number isn't known. Changing it to the PR number is the orchestrator's or the owner's call at merge.
- The README paragraph may run to four source lines. The plan says "one paragraph", and PBP-5 later caps paragraphs at six lines.
- `CHANGELOG.md`, the plan and the devlog are builder files because none of them matches `prose_paths`.
