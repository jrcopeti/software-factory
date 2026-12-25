STATUS: READY

# Prose: Archive and unarchive on the dashboard page

## Summary
- Reworded the last sentences of the archive paragraph in README.md to add the round 2 fact: the status line when a request starts.
- Left the rest of README.md alone.

## Changes
- README.md: the archive paragraph now says that a starting request clears any earlier error and shows `archive <job id>…` or `unarchive <job id>…` until the answer or the next refresh. The failure sentence now ends "until the next archive or unarchive request", matching brief-add.md. No other stale claims found.

## Acceptance criteria
12. [x] [prose] README.md describes the archive button, the /archived-jobs view with end dates and unarchive button, the header link with count, per-view footer totals and the failure message: `grep -n "archived-jobs" README.md` finds line 47, which states each fact in the Docs brief and brief-add.md (rounds 1 and 2).

## Validation
- `grep -n "archived-jobs" README.md`: found.

## Log
### Round 1
Brief mode. Wrote the new README paragraph with the humanizer pass. Committed and pushed.
### Round 2
Brief mode. No `[prose]` findings in round 1 reviews. Added the round 2 brief-add fact to the README paragraph, committed and pushed.
