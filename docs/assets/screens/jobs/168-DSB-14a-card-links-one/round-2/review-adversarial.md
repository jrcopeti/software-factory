VERDICT: CHANGES

## Summary
- I reran the round 1 breaking tests. Both pass now: a 400-digit whole-number `eur_per_usd` gives `null`, and `GET /board.json` answers 200.
- I attacked the per-request config read in `read_eur_per_usd()` again with odd files: an int over Python's 4300-digit limit (gives `ValueError`, which is caught, so it survives) and a config nested too deep for Python's json parser (it breaks).
- Broke: a config that nests too deep makes `json.loads` raise `RecursionError`. `read_eur_per_usd()` catches only `(OSError, ValueError)`, so every `GET /board.json` drops the connection. On `origin/main` the same file, written after the server starts, still gets 200, so this change caused it. The input is contrived, so the owner should weigh it. The fix is one exception class.
- Survived: the tour rule, the archive path, the toggle and storage logic, the `stage-run` swap, `stamp()`, the `hidden` CSS, and the builder's 157 unit and server tests and 19 browser board tests.

## Caused by this change
1. [build] [PROVED] A config that nests too deep to parse stops `GET /board.json` from answering. Where: `factory/lib/dashboard_server.py:83-87` (`read_eur_per_usd`, `except (OSError, ValueError)`). Python's json parser raises `RecursionError` (a `RuntimeError`, not a `ValueError`) on deep nesting. That error reaches `do_GET`, and the handler thread closes the connection with no response.
   Test: `tests/test_adv_rate.py` in the scratch worktree, run with `python3 -m unittest tests.test_adv_rate`:
   ```python
   """Adversarial: the rate function and GET /board.json on odd config files."""
   import json
   import sys
   import unittest

   from tests.harness import SOURCE, Env
   from tests.test_dashboard_server import get, serve

   sys.path.insert(0, str(SOURCE / "factory"))
   from lib.dashboard_server import eur_per_usd


   class AdvRateTest(Env):
       def test_the_rate_function_never_raises_on_a_huge_int(self):
           try:
               eur_per_usd({"dashboard": {"eur_per_usd": 10 ** 400}})
           except Exception as err:  # noqa: BLE001
               self.fail(f"raised {type(err).__name__}: {err}")

       def test_board_json_still_answers_with_a_huge_int_rate(self):
           self.write_job("001-a")
           base = serve(self)
           path = self.repo / "factory" / "config.json"
           config = json.loads(path.read_text())
           config["dashboard"] = {"eur_per_usd": "__RATE__"}
           path.write_text(json.dumps(config).replace('"__RATE__"', "1" + "0" * 400))
           status = get(base, "/board.json")[0]
           self.assertEqual(status, 200)

       def test_board_json_answers_null_when_the_config_nests_too_deep_to_parse(self):
           self.write_job("001-a")
           base = serve(self)
           path = self.repo / "factory" / "config.json"
           path.write_text('{"x": ' + "[" * 200000 + "]" * 200000 + "}")
           status, body = get(base, "/board.json")[:2]
           self.assertEqual(status, 200)

       def test_board_json_answers_with_an_int_rate_over_4300_digits(self):
           self.write_job("001-a")
           base = serve(self)
           path = self.repo / "factory" / "config.json"
           path.write_text('{"dashboard": {"eur_per_usd": 1' + "0" * 5000 + "}}")
           status = get(base, "/board.json")[0]
           self.assertEqual(status, 200)


   if __name__ == "__main__":
       unittest.main()
   ```
   Input: the server is running, then `factory/config.json` is rewritten as `{"x": [[[…]]]}` with 200000 levels of nesting.
   Expected: Requirement 6 says "An unreadable or unparsable file gives `None`", so the answer is 200 with `"eur_per_usd": null`.
   Actual: `http.client.RemoteDisconnected: Remote end closed connection without response`, on every poll. Python 3.15.3: `json.loads` raises `RecursionError`. The other three tests pass. On `origin/main`, the same file written after the server starts still gets 200 from `GET /board.json`, because the base reads the config only at start. So this change caused the bug.
   Damage: if the config becomes a file Python can't parse in this way while the dashboard runs, the board and the archive go blank until the file is fixed. This is the failure the "unparsable gives null" rule exists to prevent. The input is contrived: no owner types 200000 brackets by hand. The fix is to add `RecursionError` to the `except` in `read_eur_per_usd()` (or catch `Exception` there) and add this file to `BoardJsonRateTest`.

## Found, not caused by this change
1. [PROVED] A config that nests too deep stops the dashboard from starting. Where: `factory/lib/dashboard_server.py:63-67` (`read_cache_seconds`, called by `factory/bin/dashboard:35`), which has the same `except (OSError, ValueError)`. On `origin/main`, a test that writes the deep config and then calls `serve()` fails (`AssertionError: None is not true`, so no URL), which goes against the module's "starts on a broken one" docstring. The same input is just as contrived. It never blocks.

## Hunted, nothing broke
- Round 1 test (`10 ** 400` in the function and as a 400-digit literal over HTTP): both pass now.
- An int literal over 5000 digits in the config: `json.loads` raises `ValueError` (the int max-digits limit), which is caught, and the answer is 200 with `null`.
- `tour()` in `factory/lib/board.py`: archived jobs stay in `jobs/<id>` with an `archived` key (board.py:69-70), so the `jobs/<folder>/pr-tour/…` path is right in both views. The `type(pr) is int and pr > 0` guard and `is_file()` are covered by the builder's tests, which pass.
- `money()` and `render()`: the rate is taken only when `typeof === 'number'`. `lastRender` compares the HTML, which includes the converted cost, so a currency or rate change always redraws the cards. The totals are written outside that cache.
- `main.js`: `setCurrency()` runs at module evaluation, before the first `render` (poll awaits the fetch first). A stored value other than `eur` or `usd` counts as no choice. Storage reads and writes are in `try`. A click redraws from `lastBoard` and refreshes an open drawer.
- `chip()`: `stage-run` only for a pending chip in the current round while its stage runs (board.js:26, 29). `.flag.wait` (the rejected flag tone) is a different rule and still exists. The reduced-motion rule lists `.chip.stage-run`.
- CSS: `.icon-btn[hidden]` (0,2,0) beats `.icon-btn` and the phone rule at line 396, which sets only size.
- `stamp()`: zero-padded local getters, `getMonth() + 1`, a 24-hour clock.

## Where I ran
- Worktree: .worktrees/168-DSB-14a-card-links-one-adversarial
- Ran: `python3 -m unittest tests.test_adv_rate` → 4 tests, 1 error (`RemoteDisconnected` on the deep-nesting config). The round 1 huge-int tests and the 5000-digit test pass.
- Ran: on `origin/main`, a deep config written after `serve()` → `GET /board.json` 200 (passes). Written before `serve()` → the server does not start (fails, pre-existing).
- Ran: `python3 -m unittest tests.test_dashboard_board tests.test_dashboard_server tests.test_dashboard` → 157 tests OK
- Ran: `python3 -m unittest tests.test_dashboard_browser_board` → 19 tests OK
- No test: factory/dashboard/board.js, main.js, drawer.js, dashboard.css, dashboard.html → I attacked these by reading against the spec and ran the builder's browser board suite. None of my attacks found a gap that needed a new browser test.
- No test: CHANGELOG.md, docs/dashboard/*, README.md, templates/README.md, templates/config.json, factory/project.md, tests/harness.py, tests/fixtures/… → docs, config and fixtures, with no behaviour to break.
