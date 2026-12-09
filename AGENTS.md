# software-factory

A software factory for Claude Code: GitHub issues with the queue label go through intake, spec,
build, gate, review and approve, one PR per issue. This repo is also the first project that runs it:
it builds its own issues.

- **Overview, install and the pipeline:** `README.md`.
- **Start here:** `docs/extraction/PLAN.md`, then `DEVLOG.md` beside it. Terms: `GLOSSARY.md`.
  Decisions: `docs/adr/`. Keep each plan and devlog current.
- **License:** GPL-3.0. `NOTICE` cites the code and skills it uses; keep it and the license.
- **Hook setup, once per clone:** `git config core.hooksPath .githooks` and
  `brew install gitleaks exiftool`. The hooks also block the values in `.git/info/private-values`
  (one per line, never committed).
- **No secrets or personal data:** no keys, webhook URLs, email addresses, IP addresses, home paths
  or private repo names.
- **Public prose** (README, threat model, ADRs, GLOSSARY): agents draft it, the owner approves each
  doc in its PR.

## Rules that are easy to miss

- The profile is `factory/project.md`, and every agent reads it. Put project-specific rules there,
  not in the core files (`manifest.json` lists them). Starters are in `templates/`, and
  `templates/README.md` says how to fill them in.
- `factory/config.json` is the one source of settings. Skills, agents and docs name a key and never
  copy its value; `tests/test_config_literals.py` fails on a copied one.
- `factory/conventions.md` holds the rules every agent follows.
- The factory never merges on its own. The owner merges, unless `auto_merge.enabled` is on in
  `factory/config.json` (ADR 6). That file is protected, so only the owner edits it, and the gate fails a branch that changes it.
- `add-step` picks a new step's number with `next-number.py`: the next letter for a follow-up, the next whole number for new work, or a number the owner gives.
- `factory/bin/job` is the only writer of `factory/jobs/` (gitignored).
- `protected_paths` forbids edits, and the gate fails a branch that changes one. A PR that touches
  an `escalate_paths` match can never reach `approved`, so the owner always decides.
- `bin/software-factory update` refuses over an edited or missing core file.
- `install.sh` is the one-line installer, and `INSTALL.md` walks an agent through an install. Both
  stay out of the copied core (not in `manifest.json`), as does `templates/README.md`.
- Each job works in its own worktree at `.worktrees/<job-id>` (gitignored). Exclude `.worktrees/`
  in any tool that doesn't read `.gitignore`.

## Checks

Python 3.10+ must be first on PATH and `gh` logged in. There is no app, dev server or dependency
install. Run `bash factory/checks.sh`; CI runs it plus gitleaks and the image check. The tests in
`tests/` use a fake `gh` and never touch `factory/jobs/`.
