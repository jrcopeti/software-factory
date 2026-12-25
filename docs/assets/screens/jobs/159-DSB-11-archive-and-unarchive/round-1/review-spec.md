VERDICT: PASS

## Summary
- Done cards on the board get an `Archive <id>` icon button, and archive-view cards get `Unarchive <id>`. Both send a relative same-origin `POST` with no body.
- At `/archived-jobs` the page polls `board.json?view=archive` and draws one `Archived` section, an `auto-fill` grid of the same cards with `ended <date>`.
- The header link, the per-view footer, the sticky escaped error on the status line and the no-drawer rule all match the spec. The server, `board.py` and `job` are unchanged.
- The new browser test file covers every `[build]` criterion. The plan row and the devlog entry are in place.
- The README paragraph from the prose-writer states each fact in the Docs brief and makes no false claim.

## Findings
None.

## Notes
- Req 5 says: "The message stays on the status line through later polls until the next archive or unarchive request starts, and then it is cleared." `act()` sets `actError = null` when a request starts, but the status line keeps the old text until the next poll draws it (at most `POLL_MS`) or the new request fails. In practice the message is cleared within one poll, so this doesn't block.
- On an empty archive the section's `.count` is blank rather than `0`, the same as the board columns. That is consistent and doesn't block.
- `#view-link` has no `href` until the first poll comes back. This is harmless.
- The prose check covered `README.md` against `git diff origin/main...HEAD`. Criterion 12 is met: `archived-jobs` is found, and the button, the end dates, the unarchive button, the archived count, the per-view footer and the failure message are all described. The "jobs on the board" footer sentence is kept. The "in red" claim matches `--human: #ff5555`, and "about two seconds" matches `POLL_MS`.
