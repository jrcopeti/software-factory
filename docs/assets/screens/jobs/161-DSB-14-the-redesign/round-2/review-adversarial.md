VERDICT: PASS

## Summary
- I reran the round-1 breaking test (a long archive total at 360px and 390px). It passes now. The new rule `.totals { white-space: normal; }` at 640px or less fixes it.
- I attacked the fix with harder input: 120 archived jobs at $999.99 each, which gives a five-figure cost and a three-digit count. I tried 320px and 360px, and also 641px, 700px and 800px, just above the breakpoint where the totals still keep `nowrap`. The page did not scroll sideways at any of these widths.
- The round-2 code diff is that one CSS line. The other round-2 commits add tests or change docs and README. I found no new failure.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- Round-1 finding: `test_adv_big_archive_totals_do_not_scroll_the_phone_page_sideways` (30 archived jobs at $41.50, 360px and 390px) passes. The builder's own `test_a_long_archive_total_does_not_scroll_the_phone_page_sideways` covers the same case and also pins the totals text.
- Breakpoint edge: the totals keep `white-space: nowrap` above 640px. Even a 120-job archive at $999.99 each fits at 641px, 700px and 800px. The header's `flex-wrap: wrap` moves `.bar-end` to its own line, so there is no sideways scroll. At 320px and 360px the totals wrap at their spaces.
- Round-1 hunts I traced again on the same code: `markOpen` across redraws and on close, the drawer's `data-state` being set or deleted on each refresh, the cascade between `.card.open` and the gradient states, the specificity of the Conflict and Merged PR pills, the view switch's `aria-current` (only one link gets it, from the `ARCHIVE` constant), and the archive totals counting `board.jobs.length`. These lines did not change in round 2, and nothing broke.

## Where I ran
- Worktree: .worktrees/161-DSB-14-the-redesign-adversarial
- Ran: `python3 -m unittest tests.test_adversarial_dsb14 -v`, at commit 99aaa07, with the round-1 test plus a new test, `test_adv_huge_totals_just_above_the_phone_breakpoint`. It builds 120 archived jobs at $999.99 each and checks `scrollWidth <= innerWidth` at 320px, 360px, 641px, 700px and 800px. Result: 36 tests OK. That count includes the 34 archive browser tests the file inherits.
- No test: factory/dashboard/board.js, factory/dashboard/drawer.js, factory/dashboard/main.js, factory/dashboard.html → these files did not change since round 1. I tested and traced them in round 1, and the browser suites the gate runs cover them.
- No test: tests/*.py, README.md, docs/dashboard/*.md → tests and prose, not behaviour.
