# The dashboard

The dashboard is a local web page that shows every job of the factory as a card, from intake to
done. It is served from the repo and loads nothing from the internet.

## Starting it

Run this and open the URL it prints:

```sh
factory/bin/dashboard
```

- Without `--port`, the port comes from a hash of the project's main worktree path. It stays the
  same for a project (a job worktree gets the same one), a taken port moves to the next free one,
  and several dashboards can run at once.
- `factory/bin/dashboard --port <n>` listens on exactly that port, a whole number from 1024 to
  65535. It never moves to another port: when the port is taken, the command prints
  `dashboard: port <n> is taken` and exits 1. Put `--port` before the project path when you give
  both.
- The server's root, `/`, opens the board too, so the address without `/dashboard.html` works. The
  command still prints the `/dashboard.html` URL.
- The server listens on 127.0.0.1 only, so the page is reachable from your own machine and nowhere
  else.
- The installed version from `factory/installed.json` shows beside the logo. Nothing shows when
  there is no such file.
- The server works out every card. About every two seconds the page fetches one `board.json` from
  it and draws it.
- The top bar shows the repo name, read from the `name` key in `factory/config.json`, or else from
  the first job's issue URL.
- The footer keeps only the three `/factory` commands.

## The board

Each column holds these stages and shows who works there, plus a count of its cards:

- Intake: `intake`, `needs-info`
- Spec: `spec`
- Build: `build`, `prose`, `gate`
- Review: `review`
- Approve: `approve`
- Owner: `approved`, `needs-human`
- Done: `merged`, `rejected`

Columns are rounded trays that scroll sideways on a wide window and stack as one column on a phone.

### Cards

- The meta line shows the intake risk (low, medium or high), the cost, the token figure and how
  long the job has run, such as `45m` or `1h05m`. Once the job has ended, the time stops there.
- A B row shows the builder and prose-writer badges. Each round (R1, R2, ...) has a row with the
  gate chip and, once the gate passed, a chip per drawn reviewer (code, spec, adv, ux, ui, sec,
  mut). A Res row appears for each conflict-resolver attempt.
- A card whose job read the brain shows `brain @ <short commit>, <n> files used`. The count is the
  owner's rules that apply to the job plus the notes added for it, both as the accepted spec has
  them. One file reads `1 file used`. A job whose spec isn't accepted yet, or was accepted before the
  count was stored, shows `brain @ <short commit>` alone.
- A card waiting on the owner has a hint line: `Review PR #<n> on GitHub` (when there is a PR) and
  `or give feedback: /factory <anything>`.

### Borders and motion

- A card waiting on the owner or on the issue's author, and a card whose PR is ready to merge, has
  a coloured gradient border and a soft glow.
- A running card has a blue-violet gradient border with no glow, and a pulsing dot.
- A gate or reviewer chip whose stage is running has a solid blue border and pulses like the
  builder badge.
- A dashed chip means not started and never moves.
- Under reduced motion the pulse stops.

Each state is also named in words, so you can tell them apart without colour. The `MERGE IT`,
`your call`, `asked author` and `rejected` flags do this, as do the hint line and a
struck-through title on a rejected job. The `approved` flag always reads `MERGE IT`.

### Links and PR status

The link row, on a card and in the drawer, reads `Issue #<n>`, `PR #<n>`, `PR Tour`, then the PR
status chip.

- `Issue #<n>` is always there. `PR #<n>` appears once the job has a PR.
- `PR Tour` shows on any card whose job has a pr-tour file for its PR, Done and archived cards
  included.
- Each link opens in a new tab, and clicking one opens no drawer.
- Every card that has a PR and is not in the Done column shows one status chip, after the links.
  The drawer shows the same chip.
- The words are `Draft`, `Open`, `Mergeable`, `Conflict`, `Merged` and `Closed`. An open draft
  reads `Draft` even when it conflicts.
- When `gh` can't answer, there is no chip.
- The server asks `gh` in the background every `dashboard.pr_state_cache_seconds` and the board
  carries the last answer, so the page never waits on `gh`. The server reads the key once at
  start. A value that isn't a number falls back to the default, and a number is held inside a
  fixed range.

### Cost and tokens

- Each card shows the job's API-equivalent cost, then the tokens its agents used as one bare
  figure, such as `870`, `12.3k` or `1.2M`. Hovering over the figure shows the four counts: input,
  output, cache write and cache read.
- A job that finished before token counting was added shows the cost and no token figure, and adds
  nothing to the totals. A job synced after token counting was added that has no transcript shows
  `0`.
- On the right of the top bar, beside the status line, you see how many jobs are running, their
  total cost and their total tokens, counted over the jobs on the board. The total ends with
  `<n> tokens`, such as `1.2M tokens`, and reads zero when no listed job has a token count.
- On a phone a long total wraps at its spaces, so the page never scrolls sideways.

## The drawer

Click a card, or press Enter or Space on a focused card, to open its drawer. It keeps its shape and
slides over the board. Escape or the close button closes it.

- The header reads the job id, stage, round number, cost and run time. Below come the start and
  end times, the title and the same link row as the card.
- The start time and, once the job has ended, the end time are `DD/MM/YYYY HH:MM:SS` in local time
  on a 24-hour clock, whatever the browser's language, such as `24/12/2026 09:05:07`.
- The cost follows the currency toggle (see Themes and font).
- The file list is grouped: the job's files, then each round's. Click a file to read it rendered as
  Markdown. For a job with a brain pin, the job's own files include `digest.md`, the owner's rules and note passages
  for that job.
- An open drawer asks the server for the job's file list (`job/<id>.json`) on each poll.
- When a refresh fails, the open document and its scroll position stay, under a note with the
  error. The next good refresh removes the note. A card or file that fails to open shows the note
  alone.
- Each file's tone marker follows its first line: a dot for good, a square for a warning, a diamond
  for a stop, a hollow ring for none.

## Problems

A job folder whose `job.json` can't be read shows as a problem, with a red status bar and a banner
line, and the other cards still draw. The status line joins the problems into one red line. With
no problem it shows `jobs/` and the time of the last refresh.

These show the same way:

- a `job.json` holding `NaN`, `Infinity` or a number beyond a float's range
- a second job folder whose id an earlier folder already uses

These show as a problem line with no card:

- a `job.json` whose fields the card can't use, such as a string `round` or a non-numeric
  `cost_usd`
- a `cost_usd` string that reads as NaN or infinity, such as `"NaN"` or `"1e999"`
- a `round` above 100

A `job.json` with a UTF-8 BOM is read normally.

## The archive

Archiving takes a finished job off the board without deleting it. It changes no stage and moves no
folder. Each change is logged in the job's `events.jsonl`.

### From the command line

- `factory/bin/job archive <job>...` marks merged or rejected jobs as archived. `<job>` is a job
  id, an issue number or a step name.
- `job archive --all` archives every finished job.
- `job archive --older-than <days>` archives those that ended more than that many days ago. It
  takes a whole number of days, 0 or more.
- A finished job with no ended time is left alone.
- A job not yet merged or rejected is refused. If you name one, the command exits non-zero and
  changes no job.
- A named job already archived is skipped with a line saying so. Each run ends with a count of jobs
  changed.

### Unarchive and the kept mark

`factory/bin/job unarchive <job>...` undoes it and marks the job as kept, so `--auto` never
archives it again. Like archive, it works only on merged or rejected jobs, and a named job that
isn't archived is skipped with a line saying so. Archiving a job by hand (by name, `--all` or
`--older-than`) clears the kept mark.

### Auto-archive

- `factory/bin/job archive --auto` archives the merged and rejected jobs that ended more than
  `dashboard.archive_after_days` days ago. `/factory run` runs it once at the start of each run.
- It prints only a count line, such as `1 job archived`.
- With the key missing or `0` it does nothing and prints nothing.
- A value that isn't a whole number of days (0 or more) is refused with a message naming the key.
- Answering a question or resuming one job doesn't archive anything.

### In the browser

- Each Done card has an archive button, named `Archive <job id>` for screen readers. Click it, or
  press Enter or Space on it, and the server runs `job archive` for that job. The server accepts
  the request only when it comes from the dashboard's own page, so another site can't archive your
  jobs.
- The card leaves the board on the next refresh, about two seconds later, and the top bar's totals
  drop with it. The buttons never open the drawer.
- The Board / Archive switch sits in the top bar. Its Archive side shows the number of archived
  jobs, 0 included, and leads to `/archived-jobs`. It is drawn as the filled pill while that view
  is on screen, and the switch leads back to the board.
- That page lists the archived jobs, newest first, as a grid of the same cards. Each shows `ended`
  and the local date the job ended, and has an unarchive button named `Unarchive <job id>`.
- Unarchiving works like `job unarchive`: the job goes back to Done and is marked as kept.
- Clicking an archived card opens its drawer. The top bar counts only the archived jobs and reads
  `<n> archived`, with their cost and tokens.
- The archive's browser tab reads `Archive · Software Factory`. The board's reads
  `Software Factory`.

The status line reacts to each request. When one starts, it drops any earlier error and shows
`archive <job id>…` or `unarchive <job id>…` until the answer or the next refresh. A failed request
shows the server's message in red, or `HTTP <status>` when the server sent none, until the next
archive or unarchive request.

## Themes and font

### Theme

The dashboard has a dark and a light theme. With no choice made, the page follows the system's
setting, read once on load, so a system change takes effect on the next load.

- A 32px icon button at the right end of the header, after the status line, switches the theme.
- It shows a moon in dark and a sun in light. Its screen-reader name says which theme it switches
  to: `Switch to light theme` or `Switch to dark theme`.
- The browser keeps your choice in local storage, so it wins over the system setting later. The
  page opens straight in that theme with no flash of the other, and a page restored with the
  browser's Back button takes the theme stored since you left it.
- With storage blocked, the page follows the system setting and a toggle lasts only until reload.
- The toggle is on both the board and the archive.

### Currency

- A button just before the theme toggle shows `€` or `$`, the currency on screen. Its
  screen-reader name is `Switch to dollars` or `Switch to euro`.
- It converts the card costs, the drawer header's cost and the top bar's total, which still says
  `API-equivalent`. The rate is `dashboard.eur_per_usd`.
- A click redraws the board and the open drawer at once, without waiting for the next refresh.
- Euro shows until you choose, and the browser remembers the choice. With storage blocked, a click
  lasts until reload.
- The server sends the rate only when the key is a finite number above 0. Without the key, or with
  any other value, the page shows dollars and no button.
- `job.json`, `job summary` and the reports stay in dollars.
- The server reads the key on each refresh, so an edit shows without a restart.

### Font

The page uses the DM Sans typeface, which ships with the factory, so it loads nothing from the
internet. Its licence (SIL Open Font License) is installed beside it as
`factory/dashboard/dm-sans-OFL.txt`.
