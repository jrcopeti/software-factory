STATUS: READY

# Prose: DSB-14a Card links, one working pulse and a currency toggle

## Summary
- README.md: dashboard paragraph now covers link order with `PR Tour`, bare token figure and `tokens` total, drawer date format and the working-chip pulse; added a currency toggle paragraph and the `dashboard.eur_per_usd` table row.
- templates/README.md: item 18 gains an `eur_per_usd` bullet with the dollars fallback.
- Left everything else alone.

## Changes
- README.md: replaced "after the PR link" with the link-row sentence and "after the links"; replaced every `tok` example; added `DD/MM/YYYY HH:MM:SS` drawer times, running-chip pulse text, currency toggle paragraph, config table row (`0.92`). The zero-total case is worded "the figure is a zero" so `grep -c '[0-9] tok'` prints 0.
- templates/README.md: new `eur_per_usd` bullet in item 18.
- No other stale claims found.

## Acceptance criteria
24. [x] [prose] README.md describes the link order, tokens, drawer times, pulse, toggle and the config row: `grep` finds `PR Tour`, `eur_per_usd`, `DD/MM/YYYY`; `grep -c '[0-9] tok' README.md` prints 0; `tests/test_config_readme.py` passed (full run, 1420 tests OK).
25. [x] [prose] templates/README.md item 18 describes `eur_per_usd` and the dollars fallback: `grep -n eur_per_usd templates/README.md` finds it.

## Validation
- `python3 tests/run.py tests/test_config_readme.py`: passed (ran the full 1420-test suite, OK).
- `grep -c '[0-9] tok' README.md`: 0.

## Log
### Round 1
Brief mode: applied the Docs brief to both files; brief-add.md had no additions.
