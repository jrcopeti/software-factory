# 7. The dashboard gets its own port per project

Status: accepted, 2026-12-07

amended_by: PLAN step 28a, issue #204, 2026-12-13. The dashboard stays a static page except for one
read-only endpoint, `GET /pr-state/<n>`.

amended_by: [ADR 14](0014-the-dashboard-server-builds-the-board.md), 2026-12-20. The server builds
the board and archives jobs; the port rule below stands.

amended_by: DSB step 6, issue #429, 2026-12-21. `GET /pr-state/<n>` is gone; a background refresh in
the server puts each open PR's status on `board.json` (see
[ADR 14](0014-the-dashboard-server-builds-the-board.md)).

amended_by: IMP step 9, issue #542, 2026-12-29. `factory/bin/dashboard --port <n>` binds one named port
on `127.0.0.1` and never moves to another. When that port is taken the launcher exits 1. An agent is
given a port, and a server on a port nobody was told about can't be found again. Without `--port`, the
port per project below stands.

The dashboard is a static page served from `factory/`. `python3 -m http.server` always starts on port
8000, so a second project's dashboard cannot start while another one runs.

`factory/bin/dashboard` serves `factory/` with Python's `http.server`, so `dashboard.html` can still read
the `jobs/` directory listing. It picks the port from a sha256 of the main worktree's path (found with
`git rev-parse --git-common-dir`), mapped into 8000-8999. The same project gets the same port on every
run, and a job worktree gets the same port as the main checkout. A built-in `hash()` is not used, because
it changes on every run. If binding that port fails, the launcher tries the next one and wraps inside the
range. It binds directly and does not probe first, so another process cannot take the port in between.

It binds to `127.0.0.1` only. The default of `http.server` is all interfaces, which would put job state,
specs and reviews on the local network.

The cost is that two projects whose paths hash to the same port get different ports on different days,
depending on which one starts first. The launcher prints the full URL, so nobody has to guess. Moving or
cloning the repo changes its port.

The one endpoint, added in step 28a, shows whether a PR can merge. It runs only `gh pr view` for a
digits-only number and returns its `state` and `mergeable`. Each answer is cached for
`dashboard.pr_state_cache_seconds`, clamped to 30-300, and a failure is cached too, so a logged-out `gh`
is not called on every poll. The server is still bound to `127.0.0.1`.
