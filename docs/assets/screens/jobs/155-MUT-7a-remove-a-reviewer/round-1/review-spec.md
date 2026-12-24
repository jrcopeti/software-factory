VERDICT: PASS

## Summary
- `advance()` now calls `remove_scratch(job)` on every terminal move, outside the main-worktree condition, using one `SCRATCH_SUFFIXES` tuple and exact paths.
- The cleanup uses `check=False` git calls, unlinks symlinks, rmtrees leftover folders with `OSError` caught, and prunes once, as specced.
- Both reviewer briefs clear a leftover (remove `|| true`, `rm -rf`, prune) before their add line. The step 7b paragraph and end-of-review removal are untouched.
- Tests 9a-9e and 10 are present and drive the CLI with real worktrees. PLAN row 7a, the DEVLOG entry and the CHANGELOG line match the spec.
- `owners.prose` is empty, so the prose checks were skipped.

## Findings
None.

## Notes
- Requirement 1 ("It is the only place these suffixes appear in `factory/lib`") holds. A grep of `factory/lib` finds the suffix literals only at `machine.py:31`.
- Requirements 5 and 6 hold. The main removal stays checked, `git branch -D` is unchanged, and `remove_scratch` sits under `if stage in TERMINAL:` only.
- The scratch cleanup runs after the main worktree block, so if the checked main removal raises, the move fails as it does today. The spec's Assumptions allow this.
- The 9e test covers both a plain `-manual` folder and a git-worktree sibling (`-manual-git`), and both survive. That goes slightly beyond the spec, which asks for either one. Not a problem.
- For a symlink, `git worktree remove --force <symlink>` runs before the unlink, as requirement 2 says ("When that path exists (or is a symlink), run `git worktree remove --force <path>`"). Git may resolve the link. That is a security-lens concern, not a spec gap.
