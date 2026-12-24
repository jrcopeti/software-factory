VERDICT: PASS

## Summary
- Reviewed 76fa48a
- Static pass: the round-2 case removes each config model key and the four section keys from a full page and expects exactly that key reported. The section keys are written as literals in the test. A new section with a `model` key would not be in that loop, but `test_the_page_misses_nothing` still reports it if the guide lacks it. Rating 3.
- 4 reader mutants run plus the replants of both round-1 survivors, all killed. 0 survived.
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- tests/test_repo_agents_doc.py:42 (replant of round-1 finding 2): `sorted(keys)` -> `sorted(keys)[1:]`. Tests: `python3 -m unittest tests.test_repo_agents_doc`. killed
- tests/test_repo_agents_doc.py:41 (replant of round-1 finding 1): `keys += [section.model ...]` -> `pass`. Tests: same. killed
- tests/test_repo_agents_doc.py:41: section filter gains `and name != "recheck"`. Tests: same. killed
- tests/test_repo_agents_doc.py:57: `k not in named` -> `k not in named and k != "models.intake"`. Tests: same. killed
- tests/test_repo_agents_doc.py:40 (replant of round-1 finding 2, `models.*` key dropped): the same line in the new test also matched my sed, so both lines changed together and it survived. That run is void, since it changed the test as well. The `[1:]` mutant on line 42 covers the same gap and was killed.

## Judged claims
None.

## Notes
- A new section with a `model` key is not in the test's literal list. Rating 3.

## Where I ran
- Worktree: .worktrees/172-PBP-3a-guide-names-every-mutant
- Ran: `python3 -m unittest tests.test_repo_agents_doc` on the unmutated tree -> OK
- Ran: the same command for each mutant above -> 4 killed, 1 void
- No mutant: docs/agents.md, CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md -> Markdown, static pass only
