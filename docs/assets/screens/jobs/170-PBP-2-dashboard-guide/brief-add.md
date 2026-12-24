# Brief additions

### docs/dashboard.md
- round 1: Correction: the dashboard's port does not come from the ports key (ports gives each job's dev servers their ports). factory/bin/dashboard picks a port from a hash of the project's main worktree path, so it is stable per project and a job worktree gets the same one, and a taken port moves to the next free one. Name no port number.
- round 1: Starting it: the server listens on 127.0.0.1 only, so the page is reachable from your own machine and nowhere else.
- round 1: Correction: the Build column holds jobs in build, prose and gate, not only build and prose.
- round 1: The board: each column holds these stages: Intake (intake, needs-info), Spec (spec), Build (build, prose, gate), Review (review), Approve (approve), Owner (approved, needs-human), Done (merged, rejected). Each column head shows who works there (for example 'builder · prose-writer · gate' or 'you merge or give feedback') and the count of its cards.
- round 1: The board: the top bar shows the repo name, read from the name key in factory/config.json, or else from the first job's issue URL.
- round 1: The link row: Issue #<n> is always there, PR #<n> only once the job has a PR, and PR Tour only when the tour file exists. Each link opens in a new tab, and clicking a link opens no drawer.
- round 1: The board: the card's meta line shows the intake risk (low, medium or high), the cost, the token figure and the time the job has run, such as 45m or 1h05m, counted to its end once it has ended.
- round 1: The board: a card whose job read the brain shows a line 'brain @ <short commit>, <n> files used'. Hovering over it lists the files.
- round 1: The board: a card shows a B row with the builder and prose-writer badges (pulsing while that stage runs, else green or red), one row per round (R1, R2, ...) with the gate chip and, once the gate passed, a chip per drawn reviewer (code, spec, adv, ux, ui, sec, mut), and a Res row per conflict-resolver attempt.
- round 1: The board: the hint line on a card waiting on the owner reads 'Review PR #<n> on GitHub' (when there is a PR) and 'or give feedback: /factory <anything>'.
- round 1: The drawer: clicking a card, or pressing Enter or Space on a focused card, opens the drawer. Escape or the close button closes it.
- round 1: The drawer: its header line reads the job id, stage, round number, cost and run time, above the start and end times, the title and the same link row as the card. The file list is grouped (the job's files, then each round's), and clicking a file shows it rendered as Markdown.
- round 1: Problems: the status line shows the problems joined into one red line, and each one also gets a banner line. With no problem it shows 'jobs/' and the time of the last refresh.
- round 1: PR status chip: the server reads dashboard.pr_state_cache_seconds once at start. A value that isn't a number falls back to the default, and a number is held between 30 and 300 seconds.
- round 1: The archive: job archive --older-than refuses anything but a whole number of days, and job archive --auto refuses a dashboard.archive_after_days that isn't a whole number of days, 0 or more, with a message naming the key.
- round 1: The archive: job unarchive works only on merged or rejected jobs too. A named job not archived is skipped with a line saying so.
- round 1: The archive: the server runs an archive or unarchive request only when it comes from the dashboard's own page (its Origin), so another site can't archive your jobs.
- round 1: Currency toggle: the server sends the rate only when dashboard.eur_per_usd is a finite number above 0. The click redraws the board and the open drawer at once, without waiting for the next refresh.
- round 1: Themes: a page restored with the browser's Back button takes the theme stored since you left it.
