VERDICT: CHANGES

## Summary
- Reviewed 39838d7e3a93a0632d4de6981cafd3367f9ac919
- The round 1 survivor (`elif behind:` → `elif behind > 1:`) is now killed by `test_one_commit_behind_warns`.
- The static pass covered the round 2 changes to `base_check` in `factory/bin/preflight`: the `symbolic-ref` branch name, the explicit fetch refspec and the joined warn literal. No test has origin's base rewritten by a force-push, so nothing checks the `+` (forced update) in the new refspec.
- Ran 1 replant and 6 new mutants on lines changed since ab806a6. 6 were killed and 1 survived.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] After a force-push to origin's base, preflight says the fetch failed and never reports diverged. Mutant: factory/bin/preflight:165, `f"+refs/heads/{base}:refs/remotes/origin/{base}"` → `f"refs/heads/{base}:refs/remotes/origin/{base}"` (no forced update). Input: local main and origin/main both hold commits 1 and 2. Someone resets origin's main to 1, commits 2b and force-pushes. Then plain `preflight` runs. Wrong output it allows: git rejects the non-fast-forward update (`! [rejected] main -> origin/main (non-fast-forward)`, exit 1), so preflight prints `warn base: git fetch origin main failed (...); using the checkout as it is` where it should print the diverged line (1 ahead and 1 behind). The skill treats a fetch-failed line as "go on with the checkout as it is", so the factory runs on a base that no longer matches origin, where it should stop. I checked this in a scratch repo: the fetch without `+` exits 1, the fetch with `+` exits 0 and the counts come out as `1 1`.
   Assert: when origin's base is force-pushed to a history that drops a commit local base has, preflight prints one `warn base:` line containing `diverged` and both counts, and no `fetch ... failed` line.

## Mutants
- factory/bin/preflight:180 (replant): `elif behind:` → `elif behind > 1:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:157: `"symbolic-ref", "-q", "HEAD"` → `"symbolic-ref", "-q", "--short", "HEAD"`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:158: `.removeprefix("refs/heads/")` → `.removeprefix("refs/")`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:158: `if head.returncode == 0 else` → `if head.returncode != 0 else`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:165: explicit refspec → `base` (the round 1 form). Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:165: `+refs/heads/{base}:...` → `refs/heads/{base}:...` (no `+`). Tests: `python3 -m unittest tests.test_preflight -k Base`. survived
- factory/bin/preflight:171: `failed ({reason}); using the checkout as it is` → `failed ({reason})`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed

## Judged claims
None.

## Notes
- Rating 4 (carried from round 1): the `subprocess.TimeoutExpired` branch of the base fetch still has no test. The builder said why in build.md, and the brain timeout path has none either.
- Rating 3 (carried): no test shows that `GIT_TERMINAL_PROMPT=0` makes a remote that asks for credentials fail fast.
- Brittle test, rating 2 (carried): the `fetches()` filter in `tests/test_preflight_brain.py` depends on the brain path never sitting inside the test repo path.
- The SKILL.md, README, CHANGELOG and DEVLOG edits in round 2 are Markdown, so they got only the static pass.

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-mutant
- Ran: `python3 -m unittest tests.test_preflight -k Base` (clean) → 14 tests OK
- Ran: preflight:180 replant `elif behind > 1:` → killed (1 failure, test_one_commit_behind_warns)
- Ran: preflight:157 `--short` restored → killed (1 failure, test_a_tag_named_like_the_base_is_not_another_branch)
- Ran: preflight:158 `removeprefix("refs/")` → killed (12 failures)
- Ran: preflight:158 `returncode != 0` → killed (13 failures)
- Ran: preflight:165 refspec → `base` → killed (1 failure, test_behind_is_found_when_the_fetch_refspec_skips_the_base)
- Ran: preflight:165 drop `+` → survived (14 OK)
- Ran: preflight:171 drop "using the checkout as it is" → killed (1 failure, test_an_unfetchable_origin_warns_once_and_keeps_the_exit_code)
- Ran: a scratch bare repo with a force-pushed main, `git fetch` with and without `+` → rc 1 rejected vs rc 0 forced update, counts `1 1`
- No mutant: tests/test_preflight.py, tests/test_skill_factory.py → test code. Their target code in factory/bin/preflight was mutated instead.
- No mutant: .claude/skills/factory/SKILL.md, README.md, CHANGELOG.md, docs/improvements/PLAN.md, docs/improvements/DEVLOG.md → Markdown, static pass only.
