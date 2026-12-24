VERDICT: PASS

## Summary
- Round 3 fixed the adversarial finding about a locked scratch worktree. `remove_scratch` runs `git worktree unlock` with `check=False` before the remove.
- Both briefs now run `git worktree unlock <path>;` in the non-symlink branch, before their remove. The ordering test checks for it.
- New tests cover a locked scratch worktree and a dangling symlink. The second one kills the mutant review's survivor.
- My round 2 review had no findings. Requirements 1-13 still hold on this commit.
- `owners.prose` is empty, so I skipped both prose checks.

## Findings
None.

## Notes
- Requirement 2 says "run `git worktree remove --force <path>` with `check=False`", and requirement 7 lists remove, `rm -rf` and prune. Neither one names an unlock. The added unlock serves the stated goal, "a rerun after a crash starts clean". It also keeps requirement 4: the unlock passes `check=False` and sits inside the `try`. The step 7b paragraph and the end-of-review removal are unchanged. So this extends requirements 2 and 7 rather than adding scope, and I'm not filing it.
- In `advance`, the unlock runs only when `path.exists()` (`factory/lib/stages/machine.py:103`). Take a locked worktree whose folder is already gone. It gets no unlock, and `git worktree prune` skips locked entries, so its stale registration stays. This doesn't block the move, and no requirement covers this case. The brief's line still unlocks in that case, so a reviewer rerun recovers. This is optional follow-up, not a spec gap.
- The DEVLOG round 3 paragraph matches the code and the tests. The PLAN row and the CHANGELOG line did not change in this round and are still correct.
