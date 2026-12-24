VERDICT: PASS

## Summary
- Round 2 changed one thing in code: a new test, `test_the_dashboard_guide_is_scanned`, plus one devlog line. I attacked that test.
- I removed the `"docs/dashboard.md"` entry from `GLOBS` (the round-1 surviving mutant). The new test now fails, so the mutant is killed.
- I added a copied config value (`max_rounds 3`, `opus`) to the guide. The scan test fails, so the guide is protected.
- Nothing broke.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- GLOBS mutant: entry deleted → `tests.test_config_literals` FAILED (1 failure).
- Config-value injection into `docs/dashboard.md` → scan test FAILED, as it should.
- Unmutated branch: `tests.test_config_literals` and `tests.test_repo_links` → 27 tests OK.
- The round-1 findings were PASS and the guide text is unchanged since round 1 (the diff between rounds is the test and one devlog line).

## Where I ran
- Worktree: .worktrees/170-PBP-2-dashboard-guide-adversarial
- Ran: `python3 -m unittest tests.test_config_literals tests.test_repo_links` → 27 tests OK
- Ran: GLOBS entry removed, `python3 -m unittest tests.test_config_literals` → FAILED (mutant killed)
- Ran: `max_rounds 3 opus` appended to docs/dashboard.md, `python3 -m unittest tests.test_config_literals` → FAILED (as expected)
- No test: docs/dashboard.md, README.md, CHANGELOG.md, docs/public-prose/* → unchanged since round 1 apart from one devlog line, and prose has no behaviour to break.
