# Extraction: devlog

Append-only. Newest entry last.

## 2026-12-05: the grill, and step 1 (bootstrap)

The factory was installed in ticket-bay-bot from the code cited in `NOTICE` and adapted to the
owner's workflow there, on branch `feat/software-factory` (never merged). The owner then asked to
move it to its own repo, to export it to other projects and to showcase it.

The grill (planning-epic, step 1) settled, all on the recommended answers:

- GPL-3.0, because the code the repo includes is; copy install from tags; core vs profile; the
  owner's rules in the repo, no brain links; outside skills linked, not copied; the repo builds
  itself from step 2; ticket-bay-bot adopts it last in this epic, other projects in their own. Five
  of these became ADRs 1 to 5; the terms are in `GLOSSARY.md`.

Bootstrap, built by hand: `main` starts with LICENSE, NOTICE and a stub README; this PR adds the
factory as adapted in ticket-bay-bot, pointed at this repo, then hooks and CI from ticket-bay-bot
without its allowlists, then this plan. The first push opened with an import commit of the cited
code; the owner turned that down, so the history was rebuilt before anyone forked it, without the
imported README, DESIGN, INSTALL and examples (they described someone else's runs).

/code-review (default effort, every finding) on the bootstrap branch found 15; 14 fixed before the
PR, all in the workflow ported from ticket-bay-bot:

- An approved job whose PR was closed unmerged held the one slot forever and vanished from the
  queue: it now goes to needs-human, and every unfinished job shows in the queue.
- Branch names are the same on every attempt at an issue, so a retry hit the last attempt's branch:
  the move to spec refuses while it exists, and merged or rejected jobs delete their remote branch.
- `approved` and the parked stages had two definitions; now `PARKED` and `WAITING` in one place.
- sync-issues re-added `factory` to issues the owner had rejected, reopened issues the factory's
  merge had closed, read only the first 1000 issues, let a duplicate step issue win silently, and
  acted on the current directory's repo: it now never adds the label to an existing issue, reports
  instead of reopening, paginates, refuses duplicates, and runs in the plan's repo.
- A job branch could weaken its own secret scan: `.github/`, `.githooks/` and `.gitleaks.toml` are
  protected paths.
- Models lived in three places: `config.json` is now the only one (no `model:` in the agents, none in
  the dashboard), and preflight checks it.
- The approver was told it labels the PR itself; it doesn't run `gh`.
- preflight reported every label missing when `gh` failed; `checks.sh` listed scripts by hand (now
  a glob); the concurrency check ran on every command (now only where a job starts).

Not changed: the plan named other projects of the owner; they are public. They were removed
anyway, the owner's call: the repo is for anyone to use.

## 2026-12-05: step 2 (core vs profile, #2)

Moved every project-specific line out of the nine agents into `factory/project.md` (project and
reject rules, security hot spots, UX, UI, approver escalations); each agent's Read list names it, and
the core keeps generic wording that says to apply it. The factory skill had no project line. Added
`templates/` (starter `project.md`, `config.json`, `checks.sh`) and `manifest.json` listing the core
by path. The reject rules and hot spots moved in the same meaning; none was weakened.

## 2026-12-05: step 4 (tests for the job scripts, #18)

Added a stdlib `unittest` suite in `tests/` (29 tests) for `job`, `route` and `gate`. Each test copies
`factory/bin/*` and `config.json` into a temp repo with a local bare `origin` and a fake `gh` first on
PATH, so nothing touches GitHub or `factory/jobs/`. It covers legal and illegal moves (`job.json`
byte-identical on refusal), no merge path (static scan plus the fake `gh` log), concurrency 1, branch
names, `route` with `frontend` on and off, and gate PASS and FAIL. Two tests patch a copy of `job` to
drop the `one_job` or `require_slot` check and assert the guard tests then fail. `factory/bin/*`,
`checks.sh` and `config.json` are unchanged.

## 2026-12-05: step 3 (conventions, #3)

Wrote `factory/conventions.md` (branches, commits, plan and devlog, code review) and replaced every
`~/brain` link in the planning-epic skill and the agents with a pointer to it. `AGENTS.md` mentions
the file and `manifest.json` lists it. `grep -ri brain .claude factory` prints nothing.
