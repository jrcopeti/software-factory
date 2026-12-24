VERDICT: PASS

## Summary
- Round 3 adds one thing: a `git worktree unlock <path>` before the forced remove. It's in `remove_scratch` (`factory/lib/stages/machine.py`) and in both reviewer briefs, so a scratch worktree left locked by a crash can still be cleared.
- The unlock is an argument list with no shell, `check=False`, on the same fixed path `REPO / ".worktrees" / f"{job['id']}{suffix}"`. It runs only on the non-symlink branch, so the round 2 symlink guard still holds.
- In the briefs, the unlock sits inside the `else` branch of the `[ -L ... ]` guard and is joined with `;`. A failed unlock on an untracked folder can't skip the remove, and it can't act on a link.
- The change adds no merge, push or branch path, no new dependency, no tool-list change, and no secret, home path or personal data. The round 3 test and DEVLOG additions are clean.

## Findings
None.

## Notes
- Round 1 and 2 notes still stand, and none of them blocks. This change didn't cause them:
  - `job["id"]` is trusted from `job.json` without being checked against its folder name.
  - `REPO` resolves under the job worktree when `job advance` runs from that worktree's copy of `factory/lib`.
  - If `.worktrees/` were itself a symlink, the exact paths would resolve through it.
- Unlocking a worktree that another live run locked on purpose would let it be removed. Only a terminal move and the matching reviewer's own rerun do this, and both are the scratch path's owner, so it isn't a cross-job risk.
