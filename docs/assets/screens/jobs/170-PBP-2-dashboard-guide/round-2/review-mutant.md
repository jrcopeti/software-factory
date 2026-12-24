VERDICT: PASS

## Summary
- Reviewed a6c854253d21453ee4f371920708e3d4d9308a82
- Static pass: the only executable change is the `GLOBS` entry and the new test `test_the_dashboard_guide_is_scanned` in `tests/test_config_literals.py`. The rest is Markdown, never mutated.
- 1 replant of the round-1 survivor: now killed. No new mutants (no executable line changed beyond that).
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- tests/test_config_literals.py:52: `"docs/dashboard.md",` removed from `GLOBS` (replant). Tests: `python3 -m unittest tests.test_config_literals`. killed (1 failure)

## Judged claims
None.

## Notes
- The new test asserts the file is in the scanned list, not that a copied value in the guide is caught. The scan itself is covered by the other tests, so this is a gap rated 3.

## Where I ran
- Worktree: .worktrees/170-PBP-2-dashboard-guide-mutant
- Ran: `python3 -m unittest tests.test_config_literals` on the unmutated scratch worktree → OK, 8 tests
- Ran: `python3 -m unittest tests.test_config_literals` with the glob removed → FAILED (failures=1), killed
- No mutant: docs/dashboard.md, README.md, CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md → Markdown, never mutated
