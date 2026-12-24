DECISION: ACCEPT
RISK: medium
SURFACES: security
RESCOPED: no
TYPE: feat

## Summary
- Accepted as written: this is step 2 of `docs/improvements/PLAN.md`, and the step already has clear tasks and a Done when.
- Preflight gets a fetch of the base branch and `warn base:` lines for a checkout that is behind, diverged or on another branch. It never fails because of them.
- The factory skill runs `git pull --ff-only` only when that is safe, then runs preflight again. In every other case it stops and shows the owner the line.
- Rated medium risk with a security review. The change adds a `git fetch` to `factory/bin/` and a pull in the owner's checkout, and both are hot spots in this project.

## Scope
Build step IMP-2 as the plan row states it. The plan's Decisions bind it: preflight warns and never changes the checkout, the skill pulls only when it is safe, and the pull also comes before resumed jobs.

- **Fetch:** unless `--offline` is passed, preflight runs `git fetch origin <base>` in the repo with a timeout. `<base>` is read from the `base_branch` key in `factory/config.json`. If the fetch fails or times out, preflight prints one `warn base:` line saying the checkout is used as it is, and never fails. A remote that asks for a password must fail fast rather than hang, as the existing brain fetch does.
- **Behind and diverged:** when the local base is behind `origin/<base>`, print `warn base: local <base> is <n> commits behind origin/<base>; run git pull --ff-only`. When it is both behind and ahead, the line says diverged and gives both counts. A base that is level or only ahead prints an `ok` line.
- **Other branch:** when the checkout is on any other branch, print `warn base: the checkout is on <branch>, not <base>`.
- **Exit code:** every `warn base:` line prints with and without `--planning`. None of them makes preflight exit 1, so a run still ends with `preflight: ready` when nothing else fails. With `--offline`, there is no fetch and no line about being behind.
- **Docstring:** the preflight docstring describes all of the above, including what `--offline` skips.
- **Skill:** in `.claude/skills/factory/SKILL.md`, under Before you start. On a behind line, when the checkout is on the base branch and `git status --porcelain --untracked-files=no` prints nothing, run `git pull --ff-only`, then run preflight again, before any job starts or resumes. On a diverged line, a branch line or tracked changes, stop and show the owner the line. The skill never switches branches, and it names the `base_branch` key rather than its value.
- **Tests:** add to `tests/test_preflight.py`, using a temporary clone of a local bare repo. Cover: behind by two commits, diverged, on another branch, level, a remote that can't be fetched, and `--offline` with a stale remote. Add to `tests/test_skill_factory.py`: the skill names the pull, the second preflight run and the three cases that stop.
- **Docs:** as the plan's Docs to update table lists for step 2. In `README.md`, where it describes preflight, mention the warning and the pull. Add one Unreleased entry to `CHANGELOG.md`.

Out of scope: any push, branch switch or change to the merge path. Preflight never pulls by itself.

## Why
`factory/bin/preflight` already fetches and checks ahead/behind for the brain (`brain_refresh`), with a timeout, `GIT_TERMINAL_PROMPT=0` and warn-only failures. This step applies the same pattern to the repo's base branch, so it is contained and fits one PR. It breaks none of the reject rules in `factory/project.md`, because nothing here merges, pushes or touches `concurrency`. As the plan notes, the change touches `factory/bin/*` and `.claude/*`, which are on `escalate_paths`, so expect the job to stop at needs-human for your decision.
