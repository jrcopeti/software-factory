VERDICT: CHANGES

## Summary
- I attacked the new rate function and the `/board.json` handler with odd config values, the `tour` field rule, the currency toggle and storage logic, the `stage-run` chip swap, the drawer's `stamp()` and the CSS `hidden` override.
- Broke: if the config has a whole-number `dashboard.eur_per_usd` too big for a float (an owner typo with extra zeros), `eur_per_usd()` raises `OverflowError`. Every `GET /board.json` then drops the connection with no response, so the board and the archive both stop loading.
- Survived: the tour rule on bool, float, string, 0, negative and wrong-PR values; NaN, infinity, bool and string rates; a config that is not JSON; the toggle with storage blocked; `.icon-btn[hidden]` against the phone rules.

## Caused by this change
1. [build] [PROVED] A huge whole-number `eur_per_usd` makes `eur_per_usd()` raise, and `GET /board.json` stops answering. Where: `factory/lib/dashboard_server.py:74`. `math.isfinite(value)` turns an int into a float and raises `OverflowError` for any int above about 1.8e308. `read_eur_per_usd()` (line 79-83) catches only `(OSError, ValueError)`, so the error reaches `do_GET`.
   Test: `tests/test_adv_rate.py` in the scratch worktree, run with `python3 -m unittest tests.test_adv_rate`:
   ```python
   """Adversarial: the rate function and GET /board.json on a huge whole-number rate."""
   import json
   import sys
   import unittest

   from tests.harness import SOURCE, Env
   from tests.test_dashboard_server import get, serve

   sys.path.insert(0, str(SOURCE / "factory"))
   from lib.dashboard_server import eur_per_usd


   class AdvRateTest(Env):
       def test_the_rate_function_never_raises_on_a_huge_int(self):
           # Spec req 6: returns the value or None, never raises.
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


   if __name__ == "__main__":
       unittest.main()
   ```
   Input: `{"dashboard": {"eur_per_usd": 1000…0}}` (a 1 followed by 400 zeros, valid JSON that Python parses as an int).
   Expected: Requirement 6 says the function returns the number or `None` and never raises, and an unusable value gives `"eur_per_usd": null` in `board.json`. So the response is 200 with a number or `null`.
   Actual: `OverflowError: int too large to convert to float` from `eur_per_usd()`. Over HTTP, `http.client.RemoteDisconnected: Remote end closed connection without response`. Both tests fail. The function does not exist on `origin/main`, so this change caused the bug.
   Damage: one bad value in `factory/config.json` blanks the whole dashboard, board and archive, on every poll until the file is fixed. This is the failure the spec's "unusable gives null" rule was meant to prevent. Fix: catch `OverflowError` around the check, or compare `value <= 0` and `float(value)` inside a guarded block. Add the huge int to the unit and server tests.

## Found, not caused by this change
None.

## Hunted, nothing broke
- `tour()` in `factory/lib/board.py`: the `type(pr) is int and pr > 0` guard on `True`, `7.0`, `"7"`, `0` and `-3`, a tour file for another PR, and archived jobs. The builder's unit tests cover these and pass. The path uses `folder.name`. Relative to `/archived-jobs`, `jobs/...` resolves at the root, so the archive link works. `link()` escapes the URL.
- `eur_per_usd()` on `true`, `0`, `-1`, `"0.92"`, NaN, `Infinity` (Python's json accepts both, and `isfinite` rejects them), a missing or non-object `dashboard` block, and a config that is not JSON. A non-UTF-8 file raises `UnicodeDecodeError`, which is a `ValueError` and is caught. All give `null`.
- `money()` and `render()`: the rate is taken only when `typeof board.eur_per_usd === 'number'`, so `null` or a missing key shows dollars. The header converts the dollar sum once, as the spec asks.
- `main.js`: an invalid stored value counts as no choice, blocked storage on read and write is caught, a click before the first poll does nothing visible because the button is still `hidden`, and the button is redrawn after every `render`.
- CSS: `.icon-btn[hidden] { display: none; }` comes after `.icon-btn`, and the phone rule at line 396 sets only width and height, so the toggle stays hidden. `.chip.stage-run` has the solid border and `pulse`, and is listed in the reduced-motion rule. An idle pending chip gets no class.
- `stamp()`: zero-padding, `getMonth() + 1`, and 24-hour getters. An invalid date shows `NaN` where it used to show `Invalid Date`. Both are unreadable, so I dropped it as noise.
- The `project.md` recipe one-liner: it reads the template relative to the checkout and writes only `$tmp/factory/config.json`.

## Where I ran
- Worktree: .worktrees/168-DSB-14a-card-links-one-adversarial
- Ran: `python3 -m unittest tests.test_adv_rate` → 2 of 2 fail (OverflowError; RemoteDisconnected on GET /board.json)
- Ran: `python3 -m unittest tests.test_dashboard_board tests.test_dashboard_server` → 115 tests OK
- Ran: `git show origin/main:factory/lib/dashboard_server.py | grep -c eur_per_usd` → 0 (the function is new in this change)
- No test: factory/dashboard/board.js, main.js, drawer.js, dashboard.css, dashboard.html → I attacked these by reading against the spec. The builder's browser tests passed at the gate, and the attacks I tried (storage, hidden, rate null) turned up no gap worth a browser run.
- No test: CHANGELOG.md, docs/dashboard/*, README.md, templates/README.md, templates/config.json, tests/harness.py, tests/fixtures/... → docs and fixtures, so there was no behaviour to break. The harness pop guards a missing `dashboard` block.
