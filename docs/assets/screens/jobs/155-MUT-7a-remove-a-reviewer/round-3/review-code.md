VERDICT: PASS

## Summary
- Round 3 fixes the adversarial finding about locked scratch worktrees. `remove_scratch` now runs `git worktree unlock` with `check=False` before the forced remove, and both briefs run the unlock in the non-symlink branch before their remove.
- New CLI-driven tests cover a locked scratch worktree and a dangling symlink at a scratch path. The brief ordering test now checks that the order is symlink guard, then unlock, then remove.
- The DEVLOG step 7a entry has a round-3 paragraph. The three new commits are one-line Conventional Commits, and nothing stray was committed.
- My earlier rounds had no findings, and this round raises nothing new that blocks.

## Findings
None.

## Judgement calls
None.

## Notes
- `factory/lib/stages/machine.py:104-105`: the unlock runs only when the folder still exists. If a crash leaves a locked entry whose folder is already gone, `git worktree prune` still skips it, and a later `git worktree add` at that path would fail until someone runs `unlock` or `prune` by hand. The briefs behave the same way, because their unlock sits before `rm -rf` and they don't check whether the folder exists. This is a narrow edge case and doesn't block.
- In the briefs, `git worktree unlock ...;` on a worktree that isn't locked prints an error to the agent before the remove runs. It does no harm, but an agent might read it as a failure. Adding `2>/dev/null || true` would quieten it, though that is optional.
- `tests/test_cmd_advance.py` `test_locked_scratch_worktree_is_removed` locks only the mutant path. That is enough, because both paths go through the same loop.
- The round-1 note on the `from lib.config import REPO` import grouping in `factory/lib/stages/machine.py` still stands. It is cosmetic.
