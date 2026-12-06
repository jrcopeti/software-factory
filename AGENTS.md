# software-factory

A software factory for Claude Code: GitHub issues with the queue label go through intake → spec →
build → gate → review → approve, one PR per issue, one job at a time, and only the owner merges unless the owner turns on auto-merge.
This repo is also the first project that runs it: it builds its own issues.

- **Start here:** `docs/extraction/PLAN.md`, then `DEVLOG.md` beside it. Terms: `GLOSSARY.md`.
  Decisions: `docs/adr/`. Keep each plan and devlog current.
- **License:** GPL-3.0. `NOTICE` cites the code and skills it uses; keep it and the license.
- **Hook setup, once per clone:** `git config core.hooksPath .githooks`, and
  `brew install gitleaks exiftool`. The hooks block secrets and personal data (`.gitleaks.toml`),
  image metadata, and the values in `.git/info/private-values` (one per line, never committed).
  CI runs gitleaks and the image check on the full history.
- **No secrets or personal data:** no keys, webhook URLs, email addresses, IP addresses, home paths
  or private repo names.
- **Public prose** (README, threat model, ADRs, GLOSSARY): agents draft it, the owner approves each
  doc in its PR.

## Profile

The profile is `factory/project.md`: every agent reads it next to this file. Put project-specific
rules there, not in the core files (`manifest.json` lists them). Starters are in `templates/`.

`factory/conventions.md` holds the rules every agent follows: branches, commits, plan and devlog,
code review.

## Installer

`bin/software-factory install|update|doctor <target>` copies the `manifest.json` core and the `templates/` starters into a git repo
and records versions and hashes in `factory/installed.json`. Run it from the checkout at the version you want. It is a dry run
unless `--yes`, and `update` refuses over an edited or missing core file.

## Checks and setup

- Setup: the hook setup above, Python 3.10+ first on PATH, and `gh` logged in. There is no app, no
  dev server and no dependency install.
- Validation: `bash factory/checks.sh` (Python syntax, `config.json`, shell syntax, and the unit
  tests in `tests/` once they exist). CI runs it, plus gitleaks and the image check.
- The unit tests in `tests/` run copies of `factory/bin/*` against a fake `gh` and a local `origin`, so they
  need no network and never touch `factory/jobs/`.

## Software factory

Two phases. **Planning:** the `planning-epic` skill grills the owner, writes
`docs/<topic>/PLAN.md` and `DEVLOG.md`, opens the plan PR, and after the owner
merges it files one issue per step with the queue label. The `add-step` skill adds one step to an
existing epic the same way, without the grill. **Factory:** when the
owner says so, `/factory run` builds those issues one at a time through
intake → spec → build → gate → review → approve, one PR per issue. The factory
never merges by itself: an approved PR gets the `labels.approved` label, and the owner
merges every PR unless the owner has turned on `auto_merge.enabled` in the protected
`factory/config.json` (off by default): then `factory/bin/job merge <n>` merges an approved PR whose
checks are green and that touches no protected or escalate path (ADR 6). Models, routing, labels, ports and limits live in `factory/config.json`
(`concurrency` is 1 by default and the owner may raise it in the protected `factory/config.json`; this repo raises it and turns `auto_merge.enabled` on; `frontend: false` here, so no UX/UI review). State is in
`factory/jobs/` (gitignored); `factory/bin/job` is its only writer. Checks:
`factory/checks.sh`. Dashboard: `cd factory && python3 -m http.server`, then
open http://localhost:8000/dashboard.html.

`protected_paths` forbids edits: the gate fails a branch that changes one. `escalate_paths`
(optional) allows edits, but a PR that touches a match can never reach `approved`, so the
owner always decides.

Each job works in its own git worktree, a full checkout of the repo at
`.worktrees/<job-id>` (gitignored). A tool run from the repo root that doesn't
read `.gitignore` sees those copies too; exclude `.worktrees/` in its config.
