VERDICT: CHANGES

## Summary
- Reviewed 7e94daf76db4d72fcd4ef4b6121b76fb0669c14d
- Static pass: the only executable change is one entry in `GLOBS` in `tests/test_config_literals.py`. The rest is Markdown (guide, README, CHANGELOG, plan, devlog), which gets no mutants. No test checks that the guide is in the scanned list.
- 1 mutant run, 1 survived.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] Nothing checks that `docs/dashboard.md` is scanned for copied config values. Mutant: tests/test_config_literals.py:52, `"docs/dashboard.md",` removed from `GLOBS`. Input: a later edit puts a copied config value (a model name or a `max_rounds N` phrase) in `docs/dashboard.md`. Wrong output it allows: the suite stays green, so the guide the spec said to protect drifts from `factory/config.json` unnoticed.
   Assert: a test that fails when a copied config value sits in `docs/dashboard.md` (for example a fixture scan, or an assertion that the file is among the files the scan reads), so the guide's protection is tested rather than only listed.

## Mutants
- tests/test_config_literals.py:52: `"docs/dashboard.md",` removed from `GLOBS`. Tests: `python3 -m unittest tests.test_config_literals`. survived

## Judged claims
None.

## Notes
- The docs files (`docs/dashboard.md`, README, CHANGELOG, plan, devlog) got the static pass only. I checked no facts against the code.

## Where I ran
- Worktree: .worktrees/170-PBP-2-dashboard-guide-mutant
- Ran: `python3 -m unittest tests.test_config_literals` on the unmutated scratch worktree → OK, 7 tests
- Ran: `python3 -m unittest tests.test_config_literals` with the glob removed → OK, 7 tests (survived)
- No mutant: docs/dashboard.md, README.md, CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md → Markdown, never mutated
