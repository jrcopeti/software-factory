VERDICT: CHANGES

## Summary
- Reviewed ee6f490d53c0cb946fea81f847f3b930afc48965
- Round 3 (36543b0) left no survivors, so there was nothing to replant. build.md lists no equivalent claims. Since 36543b0 the only changed executable line is the behind line at `factory/bin/preflight:181`, so every new mutant went there. The docstring, SKILL.md, README, CHANGELOG and DEVLOG edits are prose, so they got only the static pass.
- Static pass: every `BaseBranchTest` case runs with `base_branch` set to `main`, so no test shows that the behind line fills in the configured base and doesn't just print `main`.
- I ran 5 mutants. 4 were killed. 1 survived: hard-coding `origin/main` in the command passes all 17 tests.
- A PASS would cover only the mutants listed below.

## Findings
1. [build] [SURVIVED] The behind line's fast-forward command doesn't have to name the configured base. Mutant: factory/bin/preflight:181, `run git merge --ff-only origin/{base}` → `run git merge --ff-only origin/main`. Input: a project whose `base_branch` key is `trunk`, with local `trunk` 2 commits behind `origin/trunk`. Wrong output it allows: `warn base: local trunk is 2 commits behind origin/trunk; run git merge --ff-only origin/main`. When the owner runs that command, it fails, or it tries to fast-forward `trunk` to a different branch. Owner feedback 1 asked for "the real base filled in".
   Assert: with `base_branch` set to something other than `main` (for example `trunk`) and the local base 2 behind, the behind line names `git merge --ff-only origin/trunk`, and running that command makes a second preflight run print the `ok` base line. One way to set this up: a `BaseBranchTest` variant that writes a config with another base and pushes that branch.

## Mutants
- factory/bin/preflight:181: `run git merge --ff-only origin/{base}` → `run git merge --ff-only origin/main`. Tests: `python3 -m unittest tests.test_preflight -k Base`. survived
- factory/bin/preflight:181: `run git merge --ff-only origin/{base}` → `run git merge origin/{base}`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:181: `run git merge --ff-only origin/{base}` → `run git merge --ff-only {base}`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:181: `run git merge --ff-only origin/{base}` → `run git pull --ff-only`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:181: `run git merge --ff-only origin/{base}` → `run git merge --ff-only origin/{base} ` (trailing space). Tests: `python3 -m unittest tests.test_preflight -k Base`. killed

## Judged claims
None.

## Notes
- Rating 4 (carried over): no test reaches the `subprocess.TimeoutExpired` branch of the base fetch.
- Rating 3 (carried over): no test shows that `GIT_TERMINAL_PROMPT=0` makes a remote that asks for credentials fail fast.
- Rating 3, brittle: `run_the_named_command` takes the command by splitting the warn line on `"; run "` and on whitespace. That works for this line, but a rewording or a quoted argument would break the helper without any change in behaviour.
- Rating 3, brittle (carried over): the `BeforeYouStartSkillTest` asserts pin exact skill wording.
- Rating 2, brittle (carried over): the `fetches()` filter in `tests/test_preflight_brain.py` relies on the brain path never being inside the test repo path.

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-mutant
- Ran: `python3 -m unittest tests.test_preflight -k Base` (clean, ee6f490) → 17 tests OK
- Ran: preflight:181 hard-coded `origin/main` → survived (17 OK)
- Ran: preflight:181 `--ff-only` dropped → killed (4 failures)
- Ran: preflight:181 `origin/` dropped from the command → killed (6 failures)
- Ran: preflight:181 reverted to `git pull --ff-only` → killed (6 failures)
- Ran: preflight:181 trailing space added → killed (4 failures)
- No mutant: factory/bin/preflight docstring (lines 16-19) → prose in a docstring, static pass only.
- No mutant: tests/test_preflight.py, tests/test_skill_factory.py → test code. I mutated the code they exercise in factory/bin/preflight instead.
- No mutant: .claude/skills/factory/SKILL.md, README.md, CHANGELOG.md, docs/improvements/DEVLOG.md, docs/improvements/PLAN.md → Markdown, static pass only.
