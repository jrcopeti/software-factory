ESCALATE

## Summary
- Step 7a is built and clean. When a job moves to `merged` or `rejected`, it removes `.worktrees/<job-id>-mutant` and `.worktrees/<job-id>-adversarial` by exact path and then runs `git worktree prune`. A failure in that cleanup never blocks the move.
- Before their `git worktree add`, both reviewer briefs now clear a leftover scratch worktree. A symlink is deleted without being followed, a locked worktree is unlocked, and then the commands remove the worktree, delete the folder and prune.
- Round 3 gate is `GATE: PASS` (1266 tests). All five reviews (code, spec, adversarial, mutant, security) are `VERDICT: PASS` with no findings.
- I escalate only because the change touches files on `escalate_paths` (`factory/lib/*`, `.claude/*`), and because it changes how the pipeline behaves at a terminal move.

## Why
Every acceptance criterion is met. I reran `tests.test_cmd_advance` and `tests.test_agent_reviewers` myself (71 tests OK). The change stays inside intake's Scope, and PLAN row 7a and the DEVLOG entry are both updated. But `factory/lib/stages/machine.py` and both `.claude/agents/reviewer-*.md` briefs match `escalate_paths`, and the change adds git calls and a folder delete to the stage machine's terminal move, so the owner has to merge it.

## Acceptance criteria
1. Merged move removes both scratch worktrees: met. `test_merged_removes_both_scratch_worktrees` passes, and I reran it.
2. Rejected move does the same: met. `test_rejected_removes_both_scratch_worktrees` passes.
3. Works with the main worktree already gone: met. `test_scratch_worktrees_go_when_the_main_worktree_is_gone` passes. In the diff, the cleanup sits outside the `Path(job["worktree"]).exists()` condition.
4. An untracked `-mutant` folder is deleted: met. `test_untracked_scratch_folder_is_deleted` passes.
5. A sibling `-manual` folder survives: met. `test_sibling_worktree_survives` passes.
6. One tuple, no glob: met. `SCRATCH_SUFFIXES = ("-mutant", "-adversarial")` is the only occurrence, and `machine.py` has no glob, iterdir or listdir.
7. Cleanup can't fail the move: met. I read `remove_scratch`. Unlock, remove and prune all use `check=False`, and the filesystem deletes sit in `try/except OSError`.
8. Both briefs clear a leftover before the add: met. The diff shows the guard, unlock, remove, `rm -rf` and prune lines above the add line, and `ScratchLeftoverTest` passes.
9. PLAN row 7a and DEVLOG: met. The row reads `done 2026-12-22 (#475)`, and `DEVLOG.md` ends with the step 7a entry.
10. CHANGELOG line: met. It is under `## Unreleased` → `### Fixed`, linked to #475.

## For the human
Changed files that match `escalate_paths`:
- `factory/lib/stages/machine.py` (`factory/lib/*`)
- `.claude/agents/reviewer-mutant.md` (`.claude/*`)
- `.claude/agents/reviewer-adversarial.md` (`.claude/*`)

What to decide: is it acceptable that every move to `merged` or `rejected` now runs `git worktree unlock` and `git worktree remove --force`, plus `shutil.rmtree` or unlink, on exactly `.worktrees/<job-id>-mutant` and `.worktrees/<job-id>-adversarial`, and then a repo-wide `git worktree prune`? And is it acceptable that both reviewer briefs now run `rm -rf` on their own scratch path before the add? Read `remove_scratch` in `factory/lib/stages/machine.py` and the `## Where you work` block in each brief. If that is fine, merge.

An optional follow-up, which three reviewers noted and none counted as a finding: if a scratch worktree is locked and its folder has already been deleted by hand, `advance` won't unlock it, because the unlock only runs when `path.exists()`. Its stale entry then stays in `git worktree list`. Nothing in the factory creates that state.
