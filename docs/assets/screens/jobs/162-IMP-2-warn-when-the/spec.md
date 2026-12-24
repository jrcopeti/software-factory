# Warn when the checkout is behind the base

> Issue #479: IMP-2-Warn when the checkout is behind the base

## Summary
- Spec for step IMP-2 of `docs/improvements/PLAN.md`, built as the plan row and intake's Scope state it, with no rescope.
- `factory/bin/preflight` fetches the base branch (skipped with `--offline`) and prints `warn base:` lines when the checkout is behind, diverged or on another branch. These lines never fail preflight.
- The factory skill runs `git pull --ff-only` only when the checkout is on the base branch, has no tracked changes and is only behind, then runs preflight again. Anything else stops the run with the line shown to the owner.
- Tests cover the six preflight cases with the harness's local bare origin, plus the skill text. README step 4, CHANGELOG, the plan row and the devlog are updated too.
- The job touches `factory/bin/*` and `.claude/*`, both on `escalate_paths`, so it will stop at needs-human for the owner.

## Context
- `factory/bin/preflight` is the per-session check script. `main(argv)` accepts only `--planning`, `--offline` and `--leaks`, prints one line per check through `check(name, ok, fix)` (`ok  ` / `FAIL`) and `warn(text)` (`warn ...`), and ends with `preflight: ready` or exits 1 when `failed` is non-empty. It reads settings through `from lib.config import CONFIG`. `brain_leaks` already reads `CONFIG["base_branch"]`.
- The pattern to reuse is `brain_refresh(brain)` with its helper `brain_git(path, *args, timeout=30)`. The helper runs `git -C <path>` with `GIT_TERMINAL_PROMPT=0` and a timeout, so a remote that asks for a password fails fast. `brain_refresh` fetches, catches `subprocess.TimeoutExpired`, warns on a non-zero exit and says the checkout is used "as it is". It uses `merge-base --is-ancestor` to tell level, ahead, behind and diverged apart. The new base check runs `git` in `REPO` (the checkout preflight lives in) the same way. Reuse `brain_git` for it, or rename it to a neutral name used by both. Don't write a second subprocess wrapper.
- `--offline` today skips only the brain fetch and fast-forward. `doctor` passes it, and so does the `add-step` skill (`.claude/skills/add-step/SKILL.md`, step 0). `plan-epic` runs `preflight --planning`.
- The module docstring is also the usage text (`sys.exit(__doc__.strip())` on a bad flag). It describes each check and what `--offline` skips.
- `.claude/skills/factory/SKILL.md` `## Before you start` (around line 287) currently says only: run `factory/bin/preflight` once per session, and stop on FAIL. `tests/test_skill_factory.py` reads the skill with `SOURCE / SKILL` and slices sections by heading (`OrchestratorMergeSkillTest` slices up to `## Before you start`).
- `tests/harness.py` `Env` gives every test a temp repo (`self.repo`) on `main` with the factory scripts copied in, a local bare origin (`self.origin`, remote `origin`), a fake `gh`, `self.git(...)`, `self.commit(worktree, files, message)`, `self.set_config(...)` and `self.run_cmd(...)`. `tests/test_preflight.py` runs preflight as `[sys.executable, self.repo / "factory/bin/preflight", ...]` and filters output lines by keyword. `EscalateWarningTest.test_the_warning_does_not_change_the_exit_code` is the pattern for "a warning doesn't change the exit code". `tests/test_preflight_brain.py` shows how to make a second clone of a bare remote and push commits from it.
- `tests/test_config_literals.py` fails when a skill, agent or doc copies a config value. The skill must name `base_branch` and never its value.
- Docs: README `## Using it` step 4 "Run the factory" describes `/factory run`. `CHANGELOG.md` `## Unreleased` has `### Added` entries that each end with a PR link. The epic's pair is `docs/improvements/PLAN.md` (row IMP 2, status `todo`) and `docs/improvements/DEVLOG.md`.
- All job worktrees share the repo's refs, so the new `git fetch origin <base>` moves `origin/<base>` for running jobs as well. That is harmless, because jobs already branch from `origin/<base>` and preflight runs before jobs start.

## Requirements
1. In `factory/bin/preflight`, add a base-branch check that `main` runs on every invocation, with and without `--planning`. It reads `<base>` from `CONFIG["base_branch"]` and runs its git commands in `REPO`.
2. **Fetch:** unless `--offline` is passed, run `git fetch origin <base>` in `REPO` through the existing timeout helper (`GIT_TERMINAL_PROMPT=0`, the same 30 second timeout as the brain fetch). If the fetch exits non-zero or times out, print exactly one `warn base:` line that says the fetch failed or timed out and the checkout is used as it is, and skip the behind check (req. 3).
3. **Behind / diverged / level:** after a successful fetch, compare the local branch `refs/heads/<base>` with `refs/remotes/origin/<base>`:
   - only behind by n: print `warn base: local <base> is <n> commits behind origin/<base>; run git pull --ff-only`;
   - behind by n and ahead by m: print one `warn base:` line that contains the word `diverged` and both counts;
   - level or only ahead: print one `ok` line through `check()` naming the base, for example `ok   base: local <base> is up to date with origin/<base>`.
   If either ref is missing, print one `warn base:` line saying it can't compare, and never fail.
4. **Branch:** whatever `--offline` says, when the checkout's current branch is not `<base>`, print `warn base: the checkout is on <branch>, not <base>`. A detached HEAD counts as another branch (see Assumptions).
5. **Offline:** with `--offline` there is no fetch, no fetch line and no behind, diverged or `ok` comparison line. The branch line (req. 4) still prints.
6. **Never fails:** no `warn base:` line and no git error in this check adds to `failed` or makes preflight exit 1. With nothing else failing, the run still ends with `preflight: ready`.
7. **Docstring:** the preflight module docstring says that preflight fetches `origin/<base>` (from `base_branch`), what each `warn base:` line means, that the lines never fail preflight, and that `--offline` skips the base fetch and the behind check as well as the brain fetch and fast-forward. Preflight never changes the repo's checkout.
8. **Skill:** in `.claude/skills/factory/SKILL.md` under `## Before you start`, keep the FAIL rule and add:
   - on a `warn base:` behind line, when the checkout is on the base branch (named by its `base_branch` key) and `git status --porcelain --untracked-files=no` prints nothing, run `git pull --ff-only` and then run `factory/bin/preflight` again, before any job starts or resumes;
   - on a diverged line, a branch line, or tracked changes (that status command prints something), stop and show the owner the line;
   - never switch branches;
   - name the `base_branch` key and never its value.
9. **Preflight tests:** add a `BaseBranchTest(Env)` class to `tests/test_preflight.py` (so `-k Base` selects it), with the harness's temp repo and its local bare origin. To make the origin move ahead, push commits from a second clone of the bare origin. Cover:
   - (a) local base 2 commits behind: exactly one `warn base:` line, containing `2 commits behind`, and the exit code is the same as in the level case;
   - (b) diverged: the line says `diverged` and holds both counts;
   - (c) on another branch: the line names that branch;
   - (d) level: an `ok` base line and no `warn base:` line;
   - (e) an origin that can't be fetched (for example the remote URL set to a missing path): exactly one `warn base:` fetch line and an unchanged exit code;
   - (f) `--offline` with a stale remote (origin moved ahead, local not fetched): no `warn base:` line about being behind, and no fetch (the local `origin/<base>` ref is unchanged).
   Also test that every `warn base:` line prints with `--planning` too.
10. **Skill tests:** in `tests/test_skill_factory.py`, a test reads `## Before you start` and checks that it names `git pull --ff-only`, the `git status --porcelain --untracked-files=no` condition, the second preflight run, the three stopping cases (diverged, another branch, tracked changes), "never switch branches" and the `base_branch` key.
11. **README:** update step 4 of `## Using it` as the Docs brief says (prose-writer).
12. **CHANGELOG:** add one entry under `## Unreleased` → `### Added` for the base-branch warning and the skill's pull, in the existing style. The PR link is filled in once the PR exists.
13. **Plan and devlog:** in `docs/improvements/PLAN.md`, set the IMP 2 row's Status to `done <date>` (the PR number is added once known, as other rows show it). Add a dated IMP-2 entry to `docs/improvements/DEVLOG.md` covering what was built, the decisions under Assumptions below, and anything learned. Both files are in `docs/improvements/` and nowhere else.

## Files
- factory/bin/preflight
- .claude/skills/factory/SKILL.md
- tests/test_preflight.py
- tests/test_skill_factory.py
- README.md
- CHANGELOG.md
- docs/improvements/PLAN.md
- docs/improvements/DEVLOG.md

## Docs brief
### README.md
- Section `## Using it`, step 4 **Run the factory.**: add one or two plain sentences. Before any job, `preflight` fetches the base branch and warns when the checkout is behind it, has diverged from it or is on another branch. The factory skill then runs `git pull --ff-only` itself when the checkout is on the base branch with no tracked changes and is only behind, and otherwise stops and shows the owner the warning. `--offline` skips the fetch.
- Name the setting as `base_branch` and never write its value. Write "the owner" or "you", as the surrounding text does. Change nothing else in the README.

## Acceptance criteria
1. [build] In a clone whose base branch is two commits behind its origin, preflight prints exactly one `warn base:` line containing `2 commits behind origin/` and `git pull --ff-only`, and the warning doesn't change the exit code (it still reaches `preflight: ready` when nothing else fails). Verify: `python3 -m unittest tests.test_preflight -k Base` (the behind case) passes.
2. [build] The same clone run with `--offline` prints no `warn base:` line about being behind and doesn't move the local `origin/<base>` ref. Verify: `python3 -m unittest tests.test_preflight -k Base` (the offline case) passes.
3. [build] On a branch other than the base, preflight prints `warn base: the checkout is on <branch>, not <base>` naming that branch, with and without `--planning` and with `--offline`. Verify: `python3 -m unittest tests.test_preflight -k Base` (the branch case) passes.
4. [build] A diverged base prints one `warn base:` line containing `diverged` and both counts, and a level base prints an `ok` base line and no `warn base:` line. Verify: `python3 -m unittest tests.test_preflight -k Base` passes.
5. [build] An origin that can't be fetched prints exactly one `warn base:` line saying the checkout is used as it is, and the exit code is unchanged. Verify: `python3 -m unittest tests.test_preflight -k Base` (the unfetchable case) passes.
6. [build] The preflight docstring describes the base fetch, the `warn base:` lines, that they never fail, and that `--offline` skips the base fetch and behind check. Verify: `python3 factory/bin/preflight --bogus` prints the usage text containing `warn base:` and a sentence about `--offline` skipping the base fetch.
7. [build] The factory skill's `## Before you start` names `git pull --ff-only`, the `git status --porcelain --untracked-files=no` condition, the second preflight run before any job starts or resumes, the three stopping cases, "never switch branches" and the `base_branch` key, and holds no copied config value. Verify: `python3 -m unittest tests.test_skill_factory tests.test_config_literals` passes.
8. [build] `CHANGELOG.md` has one new `## Unreleased` `### Added` entry about the base-branch warning and the pull. Verify: `grep -n "warn base" CHANGELOG.md` prints a line inside the Unreleased section.
9. [build] The IMP 2 row in `docs/improvements/PLAN.md` reads `done <date>`, and `docs/improvements/DEVLOG.md` has an IMP-2 entry. Verify: `grep -n "| IMP | 2 |" docs/improvements/PLAN.md` shows `done`, and `grep -n "IMP-2" docs/improvements/DEVLOG.md` shows the new entry heading.
10. [prose] README step 4 of `## Using it` says preflight warns when the checkout is behind the base, diverged or on another branch, and that the factory skill pulls with `git pull --ff-only` only in the safe case and otherwise stops. Verify: open `README.md` `## Using it` step 4, and `grep -n "ff-only" README.md` prints a line there.

## Out of scope
- Preflight pulling, merging, fast-forwarding, resetting or checking out anything in the repo's checkout. Only the skill pulls.
- Any `git push`, any branch switch, any change to `job merge`, the merge path or `concurrency`.
- Changing `factory/config.json` (protected) or adding a new config key or flag (for example a separate switch to turn the base check off).
- Changing how job worktrees branch, or the `add-step`/`plan-epic` skills' preflight calls. `add-step` keeps `--offline`, so it gets no behind check, which is accepted.
- Changing `doctor` or `install.sh`.
- Changing the brain fetch behaviour.
- Updating docs other than README step 4 and CHANGELOG (for example INSTALL.md or the README Configuration table).
- Follow-up proposal, not for this job: the README install section (line about `preflight`) could also mention the base check.

## Assumptions
- The behind check compares the local branch `refs/heads/<base>` with `origin/<base>`, even when the checkout is on another branch, so both a branch line and a behind line can print. Reason: the plan says "the local base branch", and the skill stops on the branch line anyway.
- A detached HEAD prints the branch line with `HEAD` (or "a detached HEAD") in place of the branch name. Reason: it is not on the base, so the skill must stop, and the plan names no other case.
- A missing local or remote base ref prints a warn-only line instead of an error. Reason: the plan says no base line fails preflight.
- A failed fetch skips the behind comparison, as `brain_refresh` does. Reason: a comparison against an old ref could tell the skill to pull for no reason, and the line already says the checkout is used as it is.
- `--offline` skips the comparison too, not only the fetch. Reason: Done when 3 needs no behind line in a clone whose `origin/<base>` may already be ahead, and intake's Scope says "no line about being behind".
- The fetch uses the same 30 second timeout as the brain fetch. Reason: the plan asks for "a timeout" without a value, and reusing the existing helper keeps the parts few.
- Acceptance tests check "still ends with `preflight: ready`" by checking that the warning doesn't change the exit code, as `EscalateWarningTest` does. Reason: other checks in the test harness (labels, skills) may fail regardless of this change.
