VERDICT: CHANGES

## Summary
- Reviewed 796c1e09cbfd393bd58f83ac29bba3e4ca7425b1
- Static pass: the tour rule and the rate function have good boundary and negative tests. The gaps are the server's handling of a missing or unreadable `factory/config.json` (spec Requirement 6) and the page's handling of a stored currency value other than `eur` or `usd` (Requirement 8).
- I planted 10 mutants: 9 on changed lines and 1 that landed by mistake on an unchanged line. 1 survived: dropping `OSError` from `read_eur_per_usd`'s except clause, so a missing config file breaks `GET /board.json`.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] A missing or unreadable config file is not tested to give a `null` rate. Mutant: factory/lib/dashboard_server.py:82, `except (OSError, ValueError):` → `except ValueError:`. Input: start the server, then delete `factory/config.json` (or make it unreadable) and request `GET /board.json`. Wrong output it allows: `read_eur_per_usd()` raises `FileNotFoundError` inside the handler, so `/board.json` fails in both views and the whole board stops refreshing. The spec says the result should be `eur_per_usd: null`. Only the not-JSON case (`ValueError`) is tested.
   Assert: with `factory/config.json` removed after the server starts, `GET /board.json` and `GET /board.json?view=archive` both answer 200 with `eur_per_usd` set to `null` and the jobs still listed.

## Mutants
- factory/lib/board.py:248: `pr > 0` → `pr >= 0`. Tests: `python3 -m unittest tests.test_dashboard_board`. killed
- factory/lib/board.py:248: `and (folder / "pr-tour" / f"tour-{pr}.html").is_file()` → `and True`. Tests: `python3 -m unittest tests.test_dashboard_board`. killed
- factory/lib/board.py:248: `type(pr) is int` → `isinstance(pr, int)`. Tests: `python3 -m unittest tests.test_dashboard_board`. killed
- factory/lib/dashboard_server.py:74: `value <= 0` → `value < 0`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (EurPerUsdTest and BoardJsonRateTest, value 0)
- factory/lib/dashboard_server.py:74: dropped `isinstance(value, bool) or`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (value True / `true`)
- factory/lib/dashboard_server.py:74: dropped `or not math.isfinite(value)`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (NaN, Infinity)
- factory/lib/dashboard_server.py:82: `except (OSError, ValueError)` → `except ValueError`. Tests: `python3 -m unittest tests.test_dashboard_server`. survived
- factory/lib/dashboard_server.py:161: `"eur_per_usd": read_eur_per_usd()` → `"eur_per_usd": eur_per_usd({})`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed
- factory/lib/dashboard_server.py:58 (unchanged `cache_seconds` line, planted by mistake because my pattern matched it before line 74): dropped `isinstance(value, bool) or`. Tests: `python3 -m unittest tests.test_dashboard_server`. killed (CacheSecondsTest.test_clamp). It counts against the cap but proves nothing about this change.
- factory/dashboard/main.js:85: dropped `if (lastBoard) render(lastBoard, ARCHIVE)` (the click's immediate redraw). Tests: `python3 -m unittest` on DashboardBoardBrowserTest's `test_with_a_rate_euro_shows_first_a_click_shows_dollars_and_a_reload_keeps_them`, `test_an_open_drawer_follows_a_click_on_the_toggle` and `test_with_storage_blocked_euro_shows_and_a_click_shows_dollars`. killed (the open-drawer test read the card still at `€4.00` after the drawer showed `$5.00`)

## Judged claims
None.

## Notes
- Rating 5: factory/dashboard/main.js:59, `storedCurrency()` treats a stored value other than `eur`/`usd` as no choice (Requirement 8: no choice shows euro). No browser test stores a value such as `gbp` and checks that euro shows and the toggle reads `€` / `Switch to dollars`. Without the check, the page would show dollars with a `$` toggle. I planted no mutant here because the cap was reached.
- Rating 4: the only test that kills the "redraw at once" mutant is `test_an_open_drawer_follows_a_click_on_the_toggle`, and it kills it only because the card is read as soon as the drawer updates, before the next 2-second poll. The other click tests wait up to 20 s and would pass on a poll redraw. Requirement 8's "without waiting for the next poll" is therefore guarded by timing, not by a direct assertion.
- Rating 3: the rate tests cover the values 0.92, 1 and 1.5, but not a very small positive rate (such as 1e-9) staying usable. The `<= 0` boundary is killed by the 0 case.
- Rating 3: board.py `tour()` has no test for a job with a positive int PR and no `pr-tour/` folder at all. The wrong-PR file case and the `is_file` mutant cover most of this.

## Where I ran
- Worktree: .worktrees/168-DSB-14a-card-links-one-mutant
- Ran: `python3 -m unittest tests.test_dashboard_board tests.test_dashboard_server` on the unmutated tree → 115 tests OK
- Ran: `python3 -m unittest` on the three DashboardBoardBrowserTest currency click tests, unmutated → 3 tests OK
- Ran: board.py:248 `pr >= 0` → FAILED (killed)
- Ran: board.py:248 `is_file()` → `True` → FAILED (killed)
- Ran: board.py:248 `isinstance(pr, int)` → FAILED (killed)
- Ran: dashboard_server.py:74 `value < 0` → FAILED (killed)
- Ran: dashboard_server.py:74 no bool check → FAILED (killed)
- Ran: dashboard_server.py:74 no isfinite → FAILED (killed)
- Ran: dashboard_server.py:82 `except ValueError` → OK (survived)
- Ran: dashboard_server.py:161 `eur_per_usd({})` → FAILED (killed)
- Ran: dashboard_server.py:58 (unchanged line, misplanted) no bool check → FAILED (killed)
- Ran: main.js:85 no immediate redraw → FAILED (killed)
- No mutant: factory/dashboard/board.js, factory/dashboard/drawer.js → cap of 10 reached. Static pass only: `money()`, the `stage-run` chip class, `tok()` and `stamp()` are each asserted by the browser tests listed in build.md.
- No mutant: factory/dashboard/dashboard.css, factory/dashboard.html, templates/config.json, tests/harness.py, the fixture HTML and the Markdown files → not executable logic of this change, or prose. Static pass only.
