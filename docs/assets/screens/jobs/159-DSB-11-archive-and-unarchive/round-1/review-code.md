VERDICT: PASS

## Summary
- Four commits add the page side of archiving: an archive button on Done cards, the `/archived-jobs` grid with unarchive buttons, the header view link and a sticky error on the status line.
- The change reuses `card()`, `render()`, `esc` and the poll loop. It adds no second fetch path, so a successful request waits for the next poll.
- The drawer's click and keydown listeners now skip buttons inside a card. One document click listener handles both mouse and keyboard on the buttons.
- Nine new browser tests drive the real page and check `job.json`. No existing test was changed. The plan row is marked done and a devlog entry is appended.
- I found no bugs and no breaches of a standard. Two smells are listed below as judgement calls.

## Findings
None.

## Judgement calls
- possible Duplicated Code: `factory/dashboard/main.js:241-246`. The problems branch still writes `status.className = 'status error'` and `status.innerHTML = ...board.problems.map((p) => esc(p)).join(' · ')` inline, right after the new `showError(text)` helper that does the same thing. The fix is `showError(board.problems.join(' · '))`, which gives the same escaped output.
- possible Repeated Switches: `factory/dashboard/board.js:83-84`. Two ternaries on the same flag sit side by side: `const act = archive ? 'unarchive' : 'archive'` and `${archive ? 'Unarchive' : 'Archive'}`. Building the label from `act` (capitalise it), or using one small map, would keep the two in step. This is minor.

## Notes
- `card(j)` in the board path now uses `.map((j) => card(j))`. That is correct and needed: without it, `map` would pass the index as `archive`.
- `viewLink` uses relative hrefs (`dashboard.html`, `archived-jobs`). They resolve correctly from both `/dashboard.html` and `/archived-jobs`, and the header-link test covers both.
- `ARCHIVE` matches only the exact path `/archived-jobs`. That fits the server, which serves only that path.
- The `docs(readme)` commit on a `feat/` branch is the prose-writer's usual commit form (`.claude/agents/prose-writer.md`), and merged jobs before this one do the same. I did not count it as a Commits breach.
- The README text and the devlog say "the owner"/"the dashboard server" and name no person.
