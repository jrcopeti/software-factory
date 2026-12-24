VERDICT: PASS

## Summary
- Reviewed 3cc9e567081933865404882d79caa3591d53d1f4
- Since 796c1e0 (my last review), the only code change is in `eur_per_usd()` in factory/lib/dashboard_server.py (lines 74-80): the overflow guard. Everything else since then is tests and docs. The static pass found no new gap rated 8 or higher.
- I replanted the round 1 survivor (`except (OSError, ValueError)` → `except ValueError`). The new removed-config test now kills it.
- I ran 6 new mutants on the changed lines and all 6 were killed. 0 survived.
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- factory/lib/dashboard_server.py:86 (replant of round 1 survivor): `except (OSError, ValueError):` → `except ValueError:`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed. `test_both_views_carry_null_and_the_jobs_when_the_config_is_removed_after_the_start` errors: the handler raises `FileNotFoundError` on the request and drops the connection, so the mutated line is reached.
- factory/lib/dashboard_server.py:74: `isinstance(value, bool) or not isinstance(...)` → `not isinstance(...)`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (value `True` / `true`)
- factory/lib/dashboard_server.py:77: `math.isfinite(value) and value > 0` → `value > 0`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (Infinity, 10**400)
- factory/lib/dashboard_server.py:77: `value > 0` → `value >= 0`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (value 0)
- factory/lib/dashboard_server.py:79: `except OverflowError: return None` → `return value`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (10**400 in both the unit test and the 400-digit config)
- factory/lib/dashboard_server.py:80: `return value if usable else None` → `return value`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (0, -1, NaN, Infinity)
- factory/lib/dashboard_server.py:78: `except OverflowError:` → `except ValueError:`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed. The two 10**400 cases error with `OverflowError`, which escapes from the mutated function.

## Judged claims
None. build.md has no `## Equivalent claims` section.

## Notes
- Rating 3, carried from round 1 and left by the builder: there is no test that a very small positive rate (for example 1e-9) stays usable, and no tour test for a job with no `pr-tour/` folder at all. Killed mutants already cover both boundaries.
- Rating 2: the round 2 browser tests (`test_a_stored_value_that_is_not_eur_or_usd_shows_euro`, `test_a_click_redraws_the_costs_at_once_without_waiting_for_a_poll`) only add tests. The page code under them did not change since round 1, so per the later-runs rule I planted no new JS mutant. Round 1's main.js:85 mutant was already killed.

## Where I ran
- Worktree: .worktrees/168-DSB-14a-card-links-one-mutant
- Ran: `python3 -m unittest tests.test_dashboard_server` on the unmutated tree → 43 tests OK
- Ran: replant dashboard_server.py:86 `except ValueError` → FAILED (errors=1, killed)
- Ran: dashboard_server.py:74 no bool check → FAILED (failures=2, killed)
- Ran: dashboard_server.py:77 no isfinite → FAILED (failures=4, killed)
- Ran: dashboard_server.py:77 `>= 0` → FAILED (failures=2, killed)
- Ran: dashboard_server.py:79 overflow returns value → FAILED (failures=2, killed)
- Ran: dashboard_server.py:80 `return value` → FAILED (failures=8, killed)
- Ran: dashboard_server.py:78 `except ValueError` → FAILED (errors=2, killed)
- Ran: `git status --porcelain` after each restore → clean
- No mutant: tests/test_dashboard_server.py, tests/test_dashboard_browser_*.py, docs/dashboard/DEVLOG.md → tests or prose changed since my last review, not executable code of this change. Static pass only.
- No mutant: factory/dashboard/*.js, factory/lib/board.py → unchanged since my last review (796c1e0), so they are outside this round's mutation scope.
