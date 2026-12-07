# 7. The dashboard gets its own port per project

Status: accepted, 2026-12-07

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
