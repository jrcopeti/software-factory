VERDICT: CHANGES

## Summary
- Reviewed ab806a65d1bcdca6fe15e7fbbd9a40ba692ff1f9
- Static pass on `base_check` in `factory/bin/preflight` and `BaseBranchTest`. Every behind test uses exactly 2 commits, so nothing tests the lower edge of the behind count. The fetch timeout branch has no test.
- Ran 10 mutants on the lines this change added. 9 were killed and 1 survived: a local base 1 commit behind passes as up to date.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] A base exactly one commit behind is reported as up to date. Mutant: factory/bin/preflight:180, `elif behind:` → `elif behind > 1:`. Input: origin/main is 1 commit ahead of local main (one push from the second clone, no local commits), plain `preflight`. Wrong output it allows: `ok   base: local main is up to date with origin/main` and no `warn base:` line, so the skill never pulls and the factory runs stale orchestration code. This is the incident the step fixes, and one merged PR is the most common way to fall behind.
   Assert: with local main 1 commit behind origin/main, preflight prints exactly `warn base: local main is 1 commits behind origin/main; run git pull --ff-only` and no `ok   base:` line. A matching 1-ahead/1-behind diverged case would also pin the `ahead and behind` edge at its smallest values.

## Mutants
- factory/bin/preflight:178: `if ahead and behind:` → `if ahead or behind:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:180: `elif behind:` → `elif behind > 1:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. survived
- factory/bin/preflight:159: `if branch != base:` → `if branch == base:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:161: `if offline:` → `if False:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:168: `if fetch.returncode != 0:` → `if fetch.returncode == 0:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:177: `ahead, behind = ...` → `behind, ahead = ...`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:295: `base_check("--offline" in argv)` → `base_check(False)`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:174: `if counts.returncode != 0:` → `if False:`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:158: `... if head.returncode == 0 else "a detached HEAD"` → `... if True else "a detached HEAD"`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed
- factory/bin/preflight:169: `" ".join(fetch.stderr.split())` → `fetch.stderr.strip()`. Tests: `python3 -m unittest tests.test_preflight -k Base`. killed

## Judged claims
None.

## Notes
- Rating 4: the `subprocess.TimeoutExpired` branch of the base fetch (factory/bin/preflight, `base_check`) has no test. If its `return` were dropped, a hung remote would crash preflight with a NameError and no `warn base:` line. A test that sets a tiny timeout or points origin at a remote that hangs would cover it. This matches the existing brain timeout path, which is also untested.
- Rating 3: `run_git` sets `GIT_TERMINAL_PROMPT=0` for the base fetch, but no test checks that a remote asking for credentials fails fast and does not hang. The same is true for the brain fetch.
- Brittle test, rating 2: `tests/test_preflight_brain.py` `fetches()` now drops log lines by checking that the repo path is not in them. That works only while the brain path is never inside the test repo path. It is fine with today's harness layout.
- SKILL.md, README, CHANGELOG, PLAN and DEVLOG are Markdown and got only the static pass. Nothing there to mutate.

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-mutant
- Ran: `python3 -m unittest tests.test_preflight -k Base` (clean) → 10 tests OK
- Ran: `python3 -m unittest tests.test_preflight_brain` (clean) → OK
- Ran: preflight:178 `and` → `or` → killed (3 failures)
- Ran: preflight:180 `elif behind:` → `elif behind > 1:` → survived (10 OK)
- Ran: preflight:159 `!=` → `==` → killed (9 failures)
- Ran: preflight:161 `if offline:` → `if False:` → killed (1 failure)
- Ran: preflight:168 `!= 0` → `== 0` → killed (8 failures)
- Ran: preflight:177 swap ahead/behind → killed (4 failures)
- Ran: preflight:295 `base_check(False)` → killed (1 failure)
- Ran: preflight:174 `if False:` → killed (1 failure)
- Ran: preflight:158 `if True else` → killed (1 failure)
- Ran: preflight:169 stderr not joined → killed (1 failure)
- No mutant: tests/test_preflight.py, tests/test_preflight_brain.py, tests/test_skill_factory.py → test code. Their target code in factory/bin/preflight was mutated instead.
- No mutant: .claude/skills/factory/SKILL.md, README.md, CHANGELOG.md, docs/improvements/PLAN.md, docs/improvements/DEVLOG.md → Markdown, static pass only.
