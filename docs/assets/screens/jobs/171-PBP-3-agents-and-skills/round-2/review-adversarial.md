VERDICT: PASS

## Summary
- Attacked the new completeness test (span matching, `job archive` versus `job unarchive`, a name only as a substring, a removed agent span). Nothing broke.
- Attacked the new allow entry: it is specific to the one skills-table row and the scan passes on the real page.
- Checked `docs/agents.md` against the criteria: heading order, the seven reviewer paragraphs, all seven model keys named, no model values (`opus`, `sonnet`, `haiku` do not appear), and the command lines against the `job` usage text.
- Ran `python3 -m unittest tests.test_config_literals tests.test_repo_agents_doc tests.test_repo_links`: 34 tests, OK. The gate's full `checks.sh` is PASS in round 2.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- `tests/test_repo_agents_doc.py`: `SPAN` handles inline spans only, so a name inside a fence or a longer span does not count. `job unarchive` is not satisfied by `job archive` spans, and `job unarchived` does not count. The source readers are non-empty and read the real sources.
- `tests/config_literals.allow` new line: matches only the `factory` skills-table cell, the scan passes, and no wider literal is allowed.
- `docs/agents.md`: stage section order, reviewer conditions (mutant via `routing`, ux and ui via the ui surface, security via the security surface), `SMALL-CONFLICT` for `job merge` and `job sync-base` against `factory/bin/job` and `factory/lib/syncbase.py`.
- `CHANGELOG.md`, PLAN row and DEVLOG entry are in the diff and match criteria 8 and 9. `README.md` is untouched.

## Where I ran
- Worktree: .worktrees/171-PBP-3-agents-and-skills-adversarial
- Ran: python3 -m unittest tests.test_config_literals tests.test_repo_agents_doc tests.test_repo_links → 34 tests, OK
- Ran: grep for the seven model keys and for model values in docs/agents.md → all keys present, no values
- No test: CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md → plain prose, checked by reading the diff
