APPROVE

## Summary
- Step 11 of the dashboard epic, page side only. Done cards get an `Archive <id>` button, `/archived-jobs` shows a grid of archived cards with end dates and `Unarchive <id>` buttons, the header links the two views, and the footer counts the view on screen.
- It took three rounds. Round 2 fixed an old error that stayed on the status line after a new request and header items that broke mid-text on a phone. Round 3 only added tests for three mutants that survived round 2.
- Round 3's gate passed: checks.sh ran 1330 tests with no failures, no protected paths changed and the leak check found nothing. All seven reviews are `VERDICT: PASS` with no findings.
- I ran the new browser test file at 5fc8f0a myself: 16 tests passed.
- No server, `factory/bin`, `factory/lib` or config change, no new dependency, and no file matches `escalate_paths`.

## Why
Every acceptance criterion is met, with tests that click and type on the real page served from a temp copy of the fixtures. The change stays inside intake's Scope and the spec's file list. The plan row and the devlog entry are updated. The page's writes go through step 10's server endpoints, which were already merged and already check `Origin`. All server text reaches the page escaped, so nothing here touches money, identity, the pipeline or the trust boundary.

## Acceptance criteria
1. Archive by click, find it at `/archived-jobs`, unarchive it back into Done: met. The round-trip test passes, and I reran it.
2. Only Done cards have an `Archive <id>` button: met. The test collects buttons from all 11 fixture cards.
3. The board footer drops by $5.00 and the archive footer shows $5.00: met (the footer totals test).
4. Enter archives, Space unarchives, and the drawer stays closed: met. The keyboard test passes. In the code, `drawer.js` skips `[data-job] button` in both its click and keydown listeners.
5. A button click opens no drawer and a title click does, in both views: met.
6. A 409 message shows escaped and stays through later polls: met. The test uses a stub `job` that prints `job: <b>nope</b>`. `act()` and `showError` route the text through `esc`.
7. The header link reads `Archive (0)`, then `Archive (1)`, and `Board` in the archive: met.
8. At 360px the archive shows one card per row with no sideways scroll, and several per row at 1280px: met. The UX review also checked this in a browser.
9. Archived cards show their end date, and a click opens the drawer: met.
10. The existing dashboard tests still pass: met. checks.sh ran the full suite with no failures.
11. Plan row and devlog: met. The `DSB | 11` row ends in `done 2026-12-22 (#482)`, and DEVLOG.md has the dated step 11 entry.
12. README describes the page side of the archive: met. A new paragraph after the `job archive` paragraph covers every fact in the Docs brief and in brief-add.md.
