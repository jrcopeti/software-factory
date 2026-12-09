# software-factory

A software factory for Claude Code: GitHub issues with the queue label go through intake, spec,
build, gate, review and approve, one PR per issue. This repo is also the first project that runs it:
it builds its own issues.

- **Overview, install and the pipeline:** `README.md`.
- **Start here:** `docs/extraction/PLAN.md`, then `DEVLOG.md` beside it. Terms: `GLOSSARY.md`.
  Decisions: `docs/adr/`. Keep each plan and devlog current.
- **Brain:** read `~/brain/` (`index.md`, `taste.md`, the guidelines) for context relevant to the job.
  Apply it; never quote it in public text.
- **Hook setup, once per clone:** `git config core.hooksPath .githooks` and
  `brew install gitleaks exiftool`. The hooks also block the values in `.git/info/private-values`
  (one per line, never committed).
- **No secrets or personal data:** no keys, webhook URLs, email addresses, IP addresses, home paths
  or private repo names.

## Rules that are easy to miss

- Project-specific rules go in `factory/project.md` (every agent reads it), not in the core files
  that `manifest.json` lists. Starters are in `templates/`.
- `factory/config.json` is the one source of settings. Skills, agents and docs name a key and never
  copy its value; `tests/test_config_literals.py` fails on a copied one.
- The factory never merges on its own unless `auto_merge.enabled` is on (ADR 6). The owner edits
  `factory/config.json`; the gate fails a branch that changes it.
- Each job works in its own worktree at `.worktrees/<job-id>` (gitignored). Exclude it in any tool
  that doesn't read `.gitignore`.

## Checks

Python 3.10+ must be first on PATH and `gh` logged in. Run `bash factory/checks.sh`; CI runs it
plus gitleaks and the image check. The tests use a fake `gh` and never touch `factory/jobs/`.
