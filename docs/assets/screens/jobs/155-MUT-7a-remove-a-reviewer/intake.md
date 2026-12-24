DECISION: ACCEPT
RISK: medium
SURFACES: security
RESCOPED: no
TYPE: fix

## Summary
- Accepted as written: step 7a of `docs/mutant-workflow/PLAN.md`, with its tasks and done-when kept as the scope.
- A job's terminal move removes the `-mutant` and `-adversarial` scratch worktrees by exact path, never by glob.
- Both reviewer briefs clear a leftover scratch worktree before their `git worktree add`, so a rerun after a crash starts clean.
- Medium risk with a security review: it adds `git` calls and a folder delete to the stage machine, and the project's rules list those as hot spots.

## Scope
Build:
- **Suffix names.** One tuple in `factory/lib` lists the scratch suffixes `-mutant` and `-adversarial`. Cleanup goes through that tuple and targets exactly `.worktrees/<job-id><suffix>` for each, never a glob or a prefix match. A sibling such as `.worktrees/<job-id>-manual` is never touched.
- **Terminal move.** When `advance` moves a job to `merged` or `rejected`, it removes each scratch worktree that exists:
  - It runs `git worktree remove --force` on the path. If the folder is still on disk afterwards (git doesn't track it), it deletes the folder. Then it runs `git worktree prune`.
  - This happens even when the job's main worktree is already gone.
  - A failed scratch removal never blocks or fails the move.
  - The main worktree's removal and the branch delete work as they do today.
- **Rerun.** `.claude/agents/reviewer-mutant.md` and `.claude/agents/reviewer-adversarial.md` each clear a leftover before their `git worktree add` line. Each runs `git worktree remove --force` on its scratch path, ignoring a failure, then deletes the folder if it is still there, then runs `git worktree prune`. The paragraph about the scratch folder that step 7b added stays.
- **Tests.**
  - In `tests/test_cmd_advance.py`:
    - a move to `merged` leaves neither scratch folder behind, and `git worktree list` names neither;
    - the same for `rejected`;
    - the scratch worktrees are removed when the main worktree is already gone;
    - a plain `-mutant` folder that git doesn't track is deleted by the move;
    - a sibling `-manual` folder survives the move.
  - In `tests/test_agent_reviewers.py`: in both briefs, the remove, the folder delete and the prune come before the add line.

Left out: cleanup on non-terminal moves such as `needs-human` and `approved`, any sweep of other folders under `.worktrees/`, and any change to the reviewers' end-of-review removal.

## Why
Today `advance` in `factory/lib/stages/machine.py` (lines 77-79) removes only `job["worktree"]`, and only when it exists. Both reviewer briefs create `.worktrees/<job-id>-<lens>` with `git worktree add` and never clear a leftover first. So a reviewer that crashes leaves its copy behind, and its next run fails on the add. The plan step is already clear and fits in one PR. It touches the trust-boundary code only to remove fixed paths, so no reject rule applies.
