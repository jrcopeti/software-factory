Closes #415

## Summary

A job that ends now removes the mutant and adversarial reviewers' scratch worktrees, and each reviewer clears a leftover one before it starts.

```text
advance(job, stage)
  ... existing main-worktree removal and branch delete (unchanged)
+ if stage in TERMINAL                       # merged or rejected, main worktree present or not
+   remove_scratch(job)
+     for suffix in SCRATCH_SUFFIXES         # ("-mutant", "-adversarial"), exact path, no glob
+       path = .worktrees/<job-id><suffix>
+       if symlink: unlink                   # never hand a link to git, it would remove the target
+       elif exists:
+         git worktree unlock path           # a crashed `add` leaves it locked
+         git worktree remove --force path
+         if still there: rmtree             # a folder git no longer tracks
+     git worktree prune
```

Every git call uses `check=False` and an `OSError` is caught, so a failed cleanup never blocks the move.

```diff
 ## Where you work   (reviewer-mutant.md and reviewer-adversarial.md)
+ if [ -L .worktrees/<job-id>-<lens> ]; then rm ...; else git worktree unlock ...; git worktree remove --force ... || true; fi
+ rm -rf .worktrees/<job-id>-<lens>
+ git worktree prune
  git worktree add --detach .worktrees/<job-id>-<lens> <branch>
```

A rerun after a crash starts clean. PLAN row 7a, DEVLOG and CHANGELOG are updated.

## Evidence

- **Before:** nothing removed the scratch worktrees, and a leftover folder made the brief's `git worktree add` fail. Every new test except the sibling one fails without the change.
  **After:** `tests/test_cmd_advance.py` (`ScratchCleanupTest`) passes:
  - `merged` and `rejected` leave neither folder, and `git worktree list` names neither.
  - Both are removed with the main worktree already gone.
  - An untracked `-mutant` folder is deleted.
  - A `<job-id>-manual` sibling, a plain folder or a git worktree, survives with its contents.
  - A symlink is unlinked and its target worktree stays.
  - A dangling symlink is unlinked.

  `tests/test_agent_reviewers.py` (`ScratchLeftoverTest`) finds the symlink check, unlock, remove, `rm -rf` and prune, in that order, before the add line in both briefs.

Review rounds found two cases now covered: `git worktree remove --force` follows a symlink and removes its target, and a worktree left locked by a crashed `add` is skipped by remove and prune.

## Merge Danger

**Door:** two-way

The code change only deletes `.worktrees/<job-id>-mutant` and `.worktrees/<job-id>-adversarial` when a job ends, and a revert restores the old behaviour.

**Blast Radius:** factory

`factory/lib/stages/machine.py` and `.claude/agents/*` are on `escalate_paths`, so the owner merges. A wrong path would delete a worktree, which is why the paths are exact, with no glob, and why the sibling and symlink tests exist.
