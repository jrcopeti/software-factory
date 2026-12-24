VERDICT: PASS

## Summary
- Reviewed 36543b033174e4d5764bea353d86f02094bc4e14
- Since 39838d7 (round 2), no executable code changed. Round 3 added one test in `tests/test_preflight.py`, two skill-text asserts in `tests/test_skill_factory.py`, and Markdown edits. So the mutants went into the `base_check` code the new force-push test runs: the fetch refspec, the diverged condition and the rev-list range.
- The round 2 survivor (the `+` dropped from the refspec) is now killed by `test_a_force_pushed_origin_is_diverged_not_a_failed_fetch`.
- I ran 1 replant and 3 new mutants. 3 were killed. 1 survived, and it is equivalent: adding `--no-force` changes nothing, because the `+` in a refspec forces the update anyway. The same force-push test passes with it, which shows this.
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- factory/bin/preflight:165 (replant): `f"+refs/heads/{base}:..."` → `f"refs/heads/{base}:..."`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:165: `"fetch", "origin"` → `"fetch", "--no-force", "origin"`. Tests: `python3 -m unittest tests.test_preflight -k Base`. survived (equivalent: the refspec's `+` still forces the update, and the force-push test still sees the diverged line)
- factory/bin/preflight:178: `if ahead and behind:` → `if ahead > 1 and behind:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:173: `{base}...refs/remotes/origin/{base}` → `{base}..refs/remotes/origin/{base}`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed

## Judged claims
None.

## Notes
- Rating 4 (carried over): no test reaches the `subprocess.TimeoutExpired` branch of the base fetch. build.md gives the reason: the brain timeout path has no such test either.
- Rating 3 (carried over): no test shows that `GIT_TERMINAL_PROMPT=0` makes a remote that asks for credentials fail fast.
- Rating 3: the new `BeforeYouStartSkillTest` asserts check exact skill wording, so a reword with the same meaning breaks them. The test is brittle, but that is how the existing asserts in this class work.
- Brittle test, rating 2 (carried over): the `fetches()` filter in `tests/test_preflight_brain.py` relies on the brain path never being inside the test repo path.
- The round 3 edits to SKILL.md, README, CHANGELOG and DEVLOG are Markdown, so they got only the static pass.

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-mutant
- Ran: `python3 -m unittest tests.test_preflight -k Base` (clean) → 15 tests OK
- Ran: preflight:165 replant, `+` dropped → killed (1 failure, test_a_force_pushed_origin_is_diverged_not_a_failed_fetch)
- Ran: preflight:165 `--no-force` added → survived (15 OK, equivalent)
- Ran: preflight:178 `ahead > 1 and behind` → killed (4 failures)
- Ran: preflight:173 `..` in place of `...` → killed (4 failures)
- No mutant: tests/test_preflight.py, tests/test_skill_factory.py → test code. I mutated the code they exercise in factory/bin/preflight instead.
- No mutant: .claude/skills/factory/SKILL.md, README.md, CHANGELOG.md, docs/improvements/DEVLOG.md → Markdown, static pass only.
