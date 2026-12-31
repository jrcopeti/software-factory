# software-factory

A software factory for Claude Code: GitHub issues with the queue label go through intake, spec,
build, gate, review and approve, one PR per issue. This repo is also the first project that runs it:
it builds its own issues.

- **Start here:** `docs/extraction/PLAN.md`, then `DEVLOG.md` beside it. Terms: `GLOSSARY.md`.
  Decisions: `docs/adr/`. Keep each plan and devlog current. A factory job never edits them: its
  builder writes `bookkeeping.md` in the job folder, and `job close-out` records it after the merge.
- **Hook setup, once per clone:** `git config core.hooksPath .githooks`. The pre-commit hook runs
  gitleaks, the owner's private values and an image-metadata check on staged changes; CI runs
  gitleaks on the full history. A repo that sets `brain.path` also needs a `pre-push` hook that calls
  `factory/bin/leak-push`, which refuses a push that copies the brain. The owner adds it, since
  the hooks are under `protected_paths`, and `preflight` warns until it is there. `git push --no-verify`
  and a clone with no `core.hooksPath` skip it, and so does a job worktree whose branch began before the
  hook was on the base branch.
- **No secrets or personal data:** no keys, webhook URLs, email addresses, IP addresses, home paths
  or private repo names.

## Rules that are easy to miss

- Project-specific rules go in `factory/project.md` (every agent reads it), not in the core files
  that `manifest.json` lists. Starters are in `templates/`.
- `factory/config.json` is the one source of settings. Skills, agents and docs name a key and never
  copy its value; `tests/test_config_literals.py` fails on a copied one.
- Each job works in its own worktree at `.worktrees/<job-id>` (gitignored). Exclude it in any tool
  that doesn't read `.gitignore`.

## Checks

Python 3.10+ must be first on PATH and `gh` logged in. Run `bash factory/checks.sh`; CI runs it
plus gitleaks and the image check. The tests use a fake `gh` and never touch `factory/jobs/`.
They run in one worker process per CPU (`tests/run.py`); set `FACTORY_TEST_JOBS` to change the count.
Runs at once share the CPUs: a worker waits for one of the machine's test slots, one per CPU.
The dashboard browser test needs `agent-browser` on PATH and fails without it. Install it with
`npm install -g agent-browser`, then `agent-browser install`.
