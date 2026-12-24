VERDICT: PASS

## Summary
- The tour path now comes from `board.py` (`tour()`), so the page's HEAD lookup (`findTour`/`tours`) is gone and one `links()` draws both the card and the drawer.
- `dashboard_server.py` gets `eur_per_usd(config)` / `read_eur_per_usd()`, built the same way as `cache_seconds`. Both board.json views carry the rate, and the config is re-read on every poll.
- Currency formatting lives in `board.js` (`money`) and the toggle in `main.js`, reusing the theme toggle's pattern of a try-wrapped storage call. There is no new module.
- `breathe` and `.chip.wait` are gone. A working gate or reviewer chip now gets `stage-run`.
- Tests cover the tour rule, the rate function and the board.json key, and the browser behaviour. The existing tests were updated to the new text, not weakened.

## Findings
None.

## Judgement calls
- possible Duplicated Code: `factory/dashboard/main.js:56` `storedCurrency()` and the click handler's `try { localStorage.setItem(...) } catch {}` repeat what `theme.js` already does. The spec asks for the pattern to be reused, and two small sites don't justify a shared helper yet. Leave it unless a third toggle shows up.
- possible Primitive Obsession: `'eur'` / `'usd'` are bare strings in `board.js` (`currency === 'eur'`) and `main.js` (`storedCurrency`, the click handler). They are small and kept in two modules, so this is fine at this size.

## Notes
- `board.js` keeps `rate` as module state that `render()` sets and `money()` reads. So `money()` is only right after the first `render()`. That holds today, because `poll()` renders before the drawer refreshes, but the ordering is implicit. A one-line comment on `money()` saying so would help.
- The toggle's click calls `refreshDrawer()` (a refetch) for the drawer header, not a redraw from the last board.json. That is harmless because `refreshDrawer` handles its own errors and the generation guard drops stale answers.
- Commits mix `docs(...)` and `fix(...)` on a `feat/` branch. `factory/conventions.md` says "The type matches the branch type", but merged history on main follows the same mixed pattern, so this is not a blocker.
- The `project.md` one-liner reads the template and only writes `$tmp/factory/config.json`, so the checkout's config is untouched.
