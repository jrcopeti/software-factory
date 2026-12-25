VERDICT: PASS

## Summary
- Round 3 changes only `tests/test_dashboard_browser_archive.py`. No page, CSS or docs file changed since `round_head` (43830bf).
- Three new tests catch the round-2 mutants that survived: every board problem on the status line, the header items at 360px and 390px, and the header link beside a long repo name at 800px.
- My round-2 review had no findings, and every requirement it checked is still met by the same source.
- The prose check holds. `README.md` did not change this round, and its claims still match the unchanged `main.js`, `board.js` and `drawer.js`.

## Findings
None.

## Notes
- The new problems test compares `#status` with `board()`'s problems joined by ` · `. That matches the current `poll()` branch `showError(board.problems.join(' · '))`, and it pins down the status-line behaviour that was already there before this job ("It also owns the status line: it shows `board.problems` (escaped with `esc`) in error style").
- The test imports `lib.board` from the source checkout to compute the expected problems. It reads the temp repo's `factory/jobs`, never the real `factory/jobs/`, so Req 10 ("runs on an `Env` temp repo with the fixtures copied in (never `factory/jobs/`)") still holds.
- The long-repo-name test writes `name` into the temp repo's `factory/config.json` only. The real config is untouched, so the out-of-scope line "Any change to `factory/config.json` or other protected paths" is not hit.
- Prose check: `owners.prose` is `README.md`. `git diff 43830bf..HEAD` touches only the test file, so this round's diff makes no README claim false. Criterion 12 is still met: `archived-jobs` is in the new paragraph, and it states each fact in the Docs brief, including the kept "jobs on the board" footer sentence and the archive's own footer count.
- Every `[build]` criterion from 1 to 11 still has a covering test or check, as my round-2 review found. The plan row and devlog entry are unchanged.
