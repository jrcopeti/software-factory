# 14. The dashboard server builds the board, and archives jobs

Status: accepted, 2026-12-20

amends: [ADR 7](0007-dashboard-port-per-project.md), which said the dashboard stays a static page
except for one read-only endpoint, and [ADR 10](0010-job-is-a-thin-cli-over-factory-lib.md), which
said `store` is the one module that reads `job.json`.

The dashboard was one static page, `factory/dashboard.html`, that worked everything out in the
browser. Every two seconds it read the `jobs/` directory listing, fetched each `job.json`, fetched the
first line of each stage and review file, and decided in JavaScript what each line meant. Two things
were wrong with that.

The rules for reading a job folder existed twice. `factory/lib/reports.py` and `factory/lib/reviews.py`
hold the ones the factory acts on, and the page held its own copy, which could drift. The page's copy
could only be tested by matching strings in its source or by driving a browser.

The Done column also only grew. With over a hundred finished jobs it was the longest thing on the
board, and the page had no way to put a job away, because it could not write.

So two things change.

**The server builds the board.** `GET /board.json` returns every job's card: its column, its rounds
with each verdict, its badges, cost, tokens, times and last known PR status. `GET /job/<id>.json`
returns the drawer's file list with each file's tone. The rules live in `factory/lib/board.py`, which
reuses `reports.py`, and they are tested with plain unit tests on the fixture jobs. The page draws
what it is given. File contents are still served as static files and rendered in the browser.

`board.py` imports nothing that reads `config.json`, so the server still starts when that file is
missing or broken. It also reads each `job.json` itself, read-only, from the folder it is given.
`store` can't do that for it: `store` is bound to `factory/jobs` and reads the config on import, and
the board must also run on the fixture jobs. `store` stays the one module that writes `job.json`.

The server refreshes each PR status in the background and puts the last known one in the board, so the
board never waits on `gh`. `GET /pr-state/<n>` goes away.

**The server writes one thing: whether a finished job is archived.** `POST /archive/<job>` and
`POST /unarchive/<job>` set or clear `archived` in a job's `job.json`, and an unarchive also marks the
job as `kept`, so the factory's own archiving of old jobs leaves it on the board. They run `job archive` or `job unarchive` as a subprocess, so
`factory/lib/store.py` is still the one module that writes `job.json`. The command refuses a job that
is not merged or rejected.

The server does not call the function in its own process. `store` takes a job's lock and holds it
until the process exits, which is right for a `job` command and wrong for a server that runs for
days: every later `job` command on that job would wait for the dashboard to stop.

A write endpoint on `127.0.0.1` can be called by any page open in the owner's browser, so the server
refuses a `POST` whose `Origin` header is not its own. It still binds to `127.0.0.1` only.

Archived is a field, not a stage. A stage says where a job is in the pipeline, and an archived job is
still merged or rejected. The job folder does not move either: the cost count and every `job <id>`
lookup find a job by that path.

A browser-side loader module that kept the directory scraping was considered and dropped. It would
have tidied the page and left the rules in two places.

The cost is a server that must track the job-folder format, where before it only served files, and a
dashboard that can change a job file, where before nothing but `job` could. The write is limited to
the archive state of a finished job, and it goes through `job`.
