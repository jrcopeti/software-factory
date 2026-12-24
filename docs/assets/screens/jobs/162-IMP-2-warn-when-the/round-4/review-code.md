VERDICT: PASS

## Summary
- Round 4 carries out owner feedback 1. The behind line, the docstring and the skill now all name `git merge --ff-only origin/<base>`, so the fast-forward lands on the same ref that preflight compared.
- The skill's new-session diff now covers `.claude CLAUDE.md AGENTS.md`, and one clause explains why `factory/project.md` is left out.
- Two new tests run the command that the behind line prints: one with no upstream, and one with an upstream on `origin/dev`. They check real repo state, not wording. `BeforeYouStartSkillTest` checks the three-path diff and that no `git pull` is left.
- CHANGELOG, DEVLOG and README now agree with the change. The commits are one-line Conventional Commits, and checks passed on ee6f490.
- My round 3 review had no findings to follow up.

## Findings
None.

## Judgement calls
None.

## Notes
- `tests/test_preflight.py` `test_the_named_command_fast_forwards_a_base_with_no_upstream`: the test runs `--set-upstream-to` and then straight away `--unset-upstream`. That makes sure an upstream existed before it was removed, which is fine, but a short comment would tell the reader why both lines are there.
- `factory/bin/preflight:181`: `origin/{base}` is a short refname. A local tag or branch literally named `origin/main` would win over `refs/remotes/origin/main` when git resolves the name. This is the same kind of edge case as round 2's tag finding, but very unlikely here. Naming `refs/remotes/origin/<base>` would rule it out, at the cost of a longer line. Not blocking.
- `README.md` step 4 still has the short broken line "On a line saying the fetch failed or the bases can't" from earlier rounds. This is cosmetic, and fixing it is the prose-writer's job.
- `run_the_named_command` takes the command from the warning text by splitting on "; run ". So if the wording changes, these tests break too. That is fine, because they exist to pin that exact command.
