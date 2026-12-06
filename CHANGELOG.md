# Changelog

## Unreleased

- **Step 8i, Stage is a pipeline phase, step is a plan row** ([#71](https://github.com/jrcopeti/software-factory/pull/71)): the agents, the factory skill and the dashboard comment call intake, spec, build, gate, review and approve "stages", so "step" only means a row of a `PLAN.md`.
  `GLOSSARY.md` has a Stage entry and the order `epic → step → issue → job`.

## v0.1.0

Released 2026-12-06 (tag `v0.1.0`).

- **Step 2, Core vs profile** ([#14](https://github.com/jrcopeti/software-factory/pull/14)): every project-specific line moved out of the agents into `factory/project.md`, which each agent reads.
  `templates/` has starter profile files and `manifest.json` lists the core.
- **Step 2a, Prices and escalate paths** ([#28](https://github.com/jrcopeti/software-factory/pull/28)): `prices_usd_per_mtok` was checked and the date is in `prices_checked`; `.claude/*`, `factory/project.md` and `CLAUDE.md` are on `escalate_paths`.
  The factory may edit them, but only the owner can approve such a PR.
- **Step 3, Conventions** ([#17](https://github.com/jrcopeti/software-factory/pull/17)): `factory/conventions.md` holds the branch, commit, plan and devlog, and code review rules.
  Agents and skills point to it instead of `~/brain`.
- **Step 4, Tests for the job scripts** ([#18](https://github.com/jrcopeti/software-factory/pull/18)): unit tests in `tests/` cover `job`, `route` and `gate` against a fake `gh`, with no network.
  They check legal and illegal moves, no merge path, concurrency, branch names and the frontend setting.
- **Step 4a, Plan and devlog move with the change** ([#25](https://github.com/jrcopeti/software-factory/pull/25)): every epic-step PR marks its PLAN row `done`, adds a DEVLOG entry and updates the docs and config it touches.
  The spec writer lists those edits and the code reviewer fails a PR that skips them.
- **Step 4b, Concurrency is a setting** ([#32](https://github.com/jrcopeti/software-factory/pull/32)): `concurrency` in `config.json` is a positive whole number, default 1, and `job` and `preflight` refuse anything else.
  ADR 5 is rewritten around it.
- **Step 4c, Auto-merge is opt-in** ([#33](https://github.com/jrcopeti/software-factory/pull/33)): `job merge <n>` merges an approved PR only when `auto_merge.enabled` is true, checks are green and no protected or escalate path changed.
  It syncs with the base first; ADR 4 is amended and ADR 6 added.
- **Step 5, Tests for sync-issues** ([#37](https://github.com/jrcopeti/software-factory/pull/37)): tests run `sync-issues.py` against a fake `gh` and cover create, update, labels, close and the dry run.
  Reopen is tested as a warning, since the script has no reopen path.
- **Step 6, Installer** ([#38](https://github.com/jrcopeti/software-factory/pull/38)): `bin/software-factory` has `install`, `update` and `doctor`, and writes `factory/installed.json`.
  Each is a dry run unless `--yes`, and `update` refuses over an edited core file.
- **Step 7, Builder uses verify-in-browser** ([#39](https://github.com/jrcopeti/software-factory/pull/39)): when the target project has `.claude/skills/verify-in-browser/`, the builder checks pages with it, as the UX and UI reviewers do.
- **Step 7a, pr-tour on escalation** ([#35](https://github.com/jrcopeti/software-factory/pull/35)): when the approver escalates a PR that changes more than `pr_tour.when_files_over` files, the factory runs pr-tour and gives the owner the path.
- **Step 7b, Dashboard status colors** ([#36](https://github.com/jrcopeti/software-factory/pull/36)): an approved job's card says "MERGE IT" in green with a green border, and needs-info is yellow.
  Needs-human stays red.
- **Step 8a, A missing review file doesn't stall a job** ([#48](https://github.com/jrcopeti/software-factory/pull/48)): when a reviewer returns without its `review-<r>.md`, the factory skill resumes it once, respawns it once, then sends the job to `needs-human`.
  Every `reviewer-*.md` says to write the file before replying, and `job`'s refusal prints the next action for each missing reviewer.
- **Step 8e, A malformed review file has a way out** ([#51](https://github.com/jrcopeti/software-factory/pull/51)): a review file with no verdict on its first line no longer blocks `advance needs-human` from `review`; `decision.md` names each missing and malformed reviewer.
- **Step 8g, The orchestrator merges after approval when auto-merge is on** ([#64](https://github.com/jrcopeti/software-factory/pull/64)): when `auto_merge.enabled` is true, the factory skill runs `job merge <issue>` right after `approved`, calling it at most 3 times in all, with `gh pr checks <pr> --watch` between calls, and spawning no pr-tour for a PR it merged (an unmerged or `needs-human` PR gets one as usual); failing checks and other refusals are reported with no retry, and exit 3 follows the resolver path.
- **Step 8b, Plan, devlog and changelog conflicts resolve by script** ([#52](https://github.com/jrcopeti/software-factory/pull/52)): a merge conflict only in `PLAN.md`, `DEVLOG.md` or `CHANGELOG.md` is resolved by `job`, keeping both sides, then gated and pushed with the hunks posted on the PR; an approved job stays approved.
  New `job sync-base <n>` runs that sync without merging the PR, and the factory skill uses it for a conflict.
- **Step 8c, Small conflicts skip the rebuild** ([#53](https://github.com/jrcopeti/software-factory/pull/53)): a conflict the script can't resolve, in files on neither path list and within `conflicts.small_lines` lines (default 20), goes to one resolver agent; `job resolve-check` refuses a resolution that changes a file that didn't conflict or too many lines, then gates, pushes and reviews the merge commit only.
  `job` and `preflight` validate the new `conflicts` block, and `templates/config.json` has it.
- **Step 8d, add-step skill** ([#54](https://github.com/jrcopeti/software-factory/pull/54)): `.claude/skills/add-step/` adds one lettered step to an existing epic without the grill: at most one question (a missing Done when), one Steps row and one DEVLOG entry, the plan PR, and after the owner merges, `sync-issues.py` (dry run, then `--yes`).
  It never files before the merge, never merges and never starts the factory; `planning-epic` points to it for a single step.
- **Step 8h, Values come from `factory/config.json`** ([#67](https://github.com/jrcopeti/software-factory/pull/67)): skills, agents and docs name config keys (`models.*`, `labels.*`, `ports.*`, `pr_tour.when_files_over`) instead of literals, and `conflicts` is named as optional.
  `tests/test_config_literals.py` fails on a bare config-owned value, with `tests/config_literals.allow` for kept defaults.
