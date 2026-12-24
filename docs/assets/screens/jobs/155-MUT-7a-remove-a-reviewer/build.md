STATUS: READY

# Build: Remove a reviewer's scratch worktree when a job ends

## Summary
- A move to `merged` or `rejected` removes `.worktrees/<job-id>-mutant` and `.worktrees/<job-id>-adversarial` by exact path, deletes a leftover folder git no longer tracks, then runs `git worktree prune`. A failure there never blocks the move.
- Round 2: a symlink at a scratch path is now unlinked without calling git, so its target worktree is never removed (adversarial finding).
- Both reviewer briefs clear a leftover (symlink-safe remove, `rm -rf`, prune) before their `git worktree add`.
- Round 3: a scratch worktree left locked by a crash during `git worktree add` is unlocked before the remove, in `advance` and in both briefs; a dangling symlink test was added.
- Draft PR #475; PLAN row 7a, DEVLOG entry (with round 2 and 3 paragraphs) and CHANGELOG line in place.

## Changes
- `factory/lib/stages/machine.py`: `SCRATCH_SUFFIXES = ("-mutant", "-adversarial")` and `remove_scratch(job)`, called from `advance()` when `stage in TERMINAL`, outside the main-worktree condition. For each suffix, the exact path `REPO / ".worktrees" / f"{job['id']}{suffix}"`: a symlink is unlinked (no git call); otherwise, if the path exists, `git worktree unlock` then `git worktree remove --force`, both with `check=False`, then `shutil.rmtree` if it is still there. `OSError` is caught. Then one `git worktree prune` with `check=False`. Main worktree removal and `git branch -D` unchanged.
- `.claude/agents/reviewer-mutant.md`, `.claude/agents/reviewer-adversarial.md`: the `## Where you work` bash block starts with `if [ -L <path> ]; then rm <path>; else git worktree unlock <path>; git worktree remove --force <path> || true; fi`, then `rm -rf <path>`, then `git worktree prune`, each from `<main checkout>`, before the add line, with a line saying why and that a symlink is deleted, never followed. The step 7b paragraph and end-of-review removal are unchanged.
- `tests/test_cmd_advance.py`: `ScratchCleanupTest`, all through `job advance` with real git worktrees: merged, rejected, main worktree gone, untracked folder, sibling survives, and (round 2) symlink unlinked with its target worktree kept, stale entry pruned, failed delete doesn't block the move, non-terminal move keeps both scratch worktrees, and (round 3) a dangling symlink is unlinked and a locked scratch worktree is removed.
- `tests/test_agent_reviewers.py`: `ScratchLeftoverTest` checks the symlink guard, unlock, remove, delete and prune appear in that order before the add line in both briefs.
- `docs/mutant-workflow/PLAN.md`: row 7a Status `done 2026-12-22 (#475)`, nothing else.
- `docs/mutant-workflow/DEVLOG.md`: step 7a entry, with round 2 and round 3 paragraphs on the review fixes.
- `CHANGELOG.md`: line under `## Unreleased` → `### Fixed`, linked to #475.

## Acceptance criteria
1. [x] [build] Moving a job with `-mutant` and `-adversarial` scratch worktrees to `merged` leaves neither folder, and `git worktree list` names neither: `test_merged_removes_both_scratch_worktrees` passes in `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers` (71 tests, OK).
2. [x] [build] The same for `rejected`: `test_rejected_removes_both_scratch_worktrees` passes in the same run.
3. [x] [build] With the main worktree already gone, a terminal move still removes both scratch worktrees: `test_scratch_worktrees_go_when_the_main_worktree_is_gone` passes (merged and rejected subtests).
4. [x] [build] A plain untracked `.worktrees/<job-id>-mutant` folder is deleted: `test_untracked_scratch_folder_is_deleted` passes.
5. [x] [build] A sibling `.worktrees/<job-id>-manual` folder survives: `test_sibling_worktree_survives` passes (plain folder and git-worktree sibling keep their contents).
6. [x] [build] One tuple, no glob: `grep -n '"-mutant", "-adversarial"' factory/lib/stages/machine.py` prints only line 31; `grep -n 'glob\|iterdir\|listdir' factory/lib/stages/machine.py` prints nothing.
7. [x] [build] Cleanup can't fail the move: in `remove_scratch` all three `run` calls (unlock, remove, prune) pass `check=False` and the unlink/remove/rmtree sit in `try ... except OSError: pass`; `test_a_failed_delete_does_not_block_the_move` (read-only subfolder) passes and fails with `except ValueError`.
8. [x] [build] Both briefs clear a leftover before the add line: `ScratchLeftoverTest` passes for both lenses; the three commands sit above the `git worktree add` line in both files.
9. [x] [build] `grep -n '| MUT | 7a |' docs/mutant-workflow/PLAN.md` row ends `done 2026-12-22 (#475)`; `tail` of `docs/mutant-workflow/DEVLOG.md` ends with the step 7a entry and its round 2 paragraph.
10. [x] [build] `grep -n 'scratch worktrees' CHANGELOG.md` prints line 269, under `## Unreleased` → `### Fixed` (line 267).

## Validation
- Round 3: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers`: 71 tests OK. `test_locked_scratch_worktree_is_removed` failed before the unlock was added. Replanting `unlock` → `pass` and `is_symlink()` → `is_symlink() and path.exists()` each fails a test (killed), file restored after each.
- Round 3: ran the briefs' new leftover lines by hand in a throwaway repo in the scratchpad, against a locked worktree and against a locked worktree whose folder was already deleted. In both cases the following `git worktree add` succeeded.
- Round 2: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers`: 69 tests OK.
- Before the code fix, `test_symlink_is_unlinked_and_its_target_kept` failed (target `work.txt` gone), as the adversarial review proved.
- Each of the mutant review's four survivors replanted in machine.py, one at a time, with `python3 -m unittest tests.test_cmd_advance.ScratchCleanupTest`: each now fails (killed), file restored after each.
- `git status --porcelain`: empty; branch level with origin.

## Log
### Round 1
Branch checked. Added the scratch cleanup to `advance()` with its tests (failing first without the change), the leftover-clearing commands in both reviewer briefs with an ordering test, opened draft PR #475, then marked PLAN row 7a done and appended the DEVLOG entry and CHANGELOG line as the last commit.

### Round 2
- review-adversarial 1 (symlink followed by `git worktree remove`, deleting the target worktree): fixed. `remove_scratch` unlinks a symlink without calling git; both briefs guard the git remove with `if [ -L ... ]; then rm ...`. New test `test_symlink_is_unlinked_and_its_target_kept` (failed before the fix); the brief test checks the guard comes first.
- review-mutant 1 (`if stage in TERMINAL` → `if True`): killing test `test_a_non_terminal_move_keeps_the_scratch_worktrees` (approved → needs-human with the PR closed).
- review-mutant 2 (`except OSError` → `except ValueError`): killing test `test_a_failed_delete_does_not_block_the_move`.
- review-mutant 3 (`if path.is_symlink()` → `if False`): killed by the symlink test.
- review-mutant 4 (prune → `pass`): killing test `test_stale_scratch_entry_is_pruned`.
- Mutant review notes (lines 99/100 equivalent, not findings; the prune-anywhere text check): no change beyond the added guard check.
- DEVLOG: added a round 2 paragraph to the step 7a entry, since the review changed what was built.

### Round 3
- review-adversarial 1 [REASONED] (a locked scratch worktree survives both cleanups, and the rerun's `git worktree add` fails): fixed. `remove_scratch` runs `git worktree unlock <path>` (`check=False`) before the remove, and both briefs run `git worktree unlock <path>;` before their remove. I kept the single `--force` the spec names. New test `test_locked_scratch_worktree_is_removed` (failed before the fix), and the brief test now checks that the unlock comes between the symlink guard and the remove.
- review-mutant 1 (`is_symlink()` → `is_symlink() and path.exists()`): killing test `test_dangling_symlink_is_unlinked`.
- Mutant notes (the skipped remove is equivalent and was not a finding; the brief check is text-only; nothing makes the git calls fail): no change.
- DEVLOG: added a round 3 paragraph to the step 7a entry.
