VERDICT: PASS

## Summary
- Round 3 left `factory/bin/preflight` alone. It adds a test for the refspec's forced update and a skill rule to stop for a new session when the pull changes `.claude`.
- `test_a_force_pushed_origin_is_diverged_not_a_failed_fetch` builds a real force-push from the second clone and checks for exactly one diverged line, 1 ahead and 1 behind. Without the `+`, this case would print a fetch-failed line, so the test kills the round 2 mutant.
- The skill's `ORIG_HEAD` check sits inside the behind-line bullet, so it runs only after a pull that worked. `BeforeYouStartSkillTest` checks both new sentences. The CHANGELOG, README and DEVLOG all describe the change the same way.
- My round 2 review had no findings to follow up. The commits are one-line Conventional Commits, and checks passed on this head.

## Findings
None.

## Judgement calls
None.

## Notes
- `README.md` step 4: after the new sentence was inserted, the text wasn't rewrapped, so "On a line saying the fetch failed or the bases can't" sits on its own short line. This is cosmetic, and fixing it is the prose-writer's job.
- `docs/improvements/DEVLOG.md`: commit 56d5e37 is called "log the round 2 review fixes" but was made in build round 3. The paragraph counts review rounds, not build rounds, so the two match. Its "Left open" sentence records a gap and files no issue, so it isn't a follow-up finding.
- The new test asserts "1 commits ahead and 1 behind" word for word, like the round 2 tests. If the wording is ever pluralised properly, this test has to change along with the others.
