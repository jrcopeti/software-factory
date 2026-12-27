VERDICT: PASS

## Summary
- Round 3 adds one commit, 5fc8f0a, and it only touches tests. It adds three browser tests in `tests/test_dashboard_browser_archive.py` for the three mutants that survived in round 2.
- The new tests check two things. The status line must name every board problem. Each header item must stay on one line at 360px and 390px, and beside a long repo name at 800px.
- There is no source change, so the dashboard code is the same as the code I passed in round 2. My one round-2 judgement call (a `showStatus` helper) was optional, and the builder left it as it was.
- The commit message is a one-line Conventional Commit. The `sys.path.insert` plus `from lib.board import board` import is the same as in `tests/test_dashboard_browser_board.py`.
- I found no bugs, breached standards or weakened tests.

## Findings
None.

## Judgement calls
None.

## Notes
- `test_the_status_line_names_every_board_problem` gets the expected text from the real `board()` and doesn't hard-code it. It also checks that there are two problems before it opens the page. That is a sound way to test, and it doesn't depend on how the code is written.
- `test_the_header_link_stays_on_one_line_beside_a_long_repo_name` never checks that the long name actually reached `#repo`. If `board.py` stopped reading `config.json` `name`, the test would pass without testing anything. One assert on `#repo`'s text would guard against that. This is optional: build.md says the mutant replay killed the `nowrap` mutant, so the test does work today.
- The `HEADER` probe counts the distinct tops of a Range's client rects and leaves out boxes 8px or shorter (the status dot). The comment explains why, and build.md records why measuring box height failed. That level of comment matches the other probes in the file.
- The DEVLOG is unchanged this round. That is consistent: the round only adds tests and has no source change, and the step 11 entry already has its review line.
