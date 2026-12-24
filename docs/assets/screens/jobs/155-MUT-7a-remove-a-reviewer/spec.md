# Remove a reviewer's scratch worktree when a job ends

> Issue #415: MUT-7a-Remove a reviewer's scratch worktree

## Summary
- Step 7a of `docs/mutant-workflow/PLAN.md`, built from intake's scope as written, with no rescope.
- A move to `merged` or `rejected` removes `.worktrees/<job-id>-mutant` and `.worktrees/<job-id>-adversarial` by exact path, then runs `git worktree prune`. A failure here never blocks the move.
- Both reviewer briefs clear a leftover scratch worktree before their `git worktree add`, so a rerun after a crash starts clean.
- New tests go in `tests/test_cmd_advance.py` and `tests/test_agent_reviewers.py`. PLAN row, DEVLOG entry and CHANGELOG line are updated. No prose-path file changes.

## Context
- `factory/lib/stages/machine.py`, `advance()`: the only place a job reaches a terminal stage (`TERMINAL = {"merged", "rejected"}` in `factory/lib/store.py`). Today, near the end, it runs:
  `if stage in TERMINAL and Path(job["worktree"]).exists():` then `git worktree remove --force <worktree>` (checked) and `git branch -D <branch>` (`check=False`). Nothing touches the reviewers' scratch worktrees.
- `factory/lib/tools.py`: `run(cmd, cwd=REPO, check=True)` is the shared subprocess helper. It raises `ToolFailed` on a non-zero exit when `check` is true. `REPO` comes from `factory/lib/config.py`. `factory/lib/commands.py` builds a job's worktree path as `REPO / ".worktrees" / job_id`. The scratch paths use the same base: `REPO / ".worktrees" / f"{job['id']}{suffix}"`.
- `.claude/agents/reviewer-mutant.md` and `.claude/agents/reviewer-adversarial.md`, `## Where you work`: each has a fenced bash block with `cd <main checkout> && git worktree add --detach .worktrees/<job-id>-<lens> <branch>`. Next comes the step 7b paragraph on the `rev-parse --absolute-git-dir` scratch folder, then the end-of-review `git worktree remove --force .worktrees/<job-id>-<lens>`. Nothing clears a leftover before the add, so the add fails when a crashed run left the folder.
- Tests: `tests/test_cmd_advance.py` (classes on `tests.harness.Env`, `NextEnv`, `RouteEnv`). `Env.make_worktree(job_id, branch)` makes a real git worktree under `self.repo / ".worktrees"`. `write_job(stage=..., pr=..., branch=...)` writes a job, and `set_pr(n, "MERGED")` makes `advance <id> merged` legal (see `tests/test_stage_waiting.py` `WaitingNoMergeTest`). `tests/test_agent_reviewers.py` reads the briefs with `tests.prompt_text.section`. `test_scratch_worktree_is_made_and_removed` and the step 7b test already check the `## Where you work` text.
- Epic docs: `docs/mutant-workflow/PLAN.md` row `| MUT | 7a | ... | todo |`, plus the "Docs to update" row for 7a (`CHANGELOG.md`). Beside it is `docs/mutant-workflow/DEVLOG.md`, with dated `## 2026-12-22: step 7b, ... (#469)` entries as the format to follow. `CHANGELOG.md` has `## Unreleased` with `### Fixed`.
- `CHANGELOG.md`, the briefs, the tests and the epic docs are not in `prose_paths`, so the builder edits all of them. `.claude/*` and `factory/lib/*` are on `escalate_paths`, so the approver escalates and the owner merges. No file here is on `protected_paths`.

## Requirements
1. Add one module-level tuple in `factory/lib` naming the scratch suffixes, exactly `("-mutant", "-adversarial")`, e.g. `SCRATCH_SUFFIXES` in `factory/lib/stages/machine.py`. It is the only place these suffixes appear in `factory/lib`.
2. In `advance()`, when `stage in TERMINAL`, for each suffix in that tuple, compute exactly `REPO / ".worktrees" / f"{job['id']}{suffix}"`. Use no glob, no prefix match and no directory listing. When that path exists (or is a symlink), run `git worktree remove --force <path>` with `check=False`. If the path is still on disk afterwards, delete it. A symlink is unlinked and never followed. A folder is removed with `shutil.rmtree`. After the loop, run `git worktree prune` once with `check=False`, from `REPO`.
3. This scratch cleanup runs whether or not `job["worktree"]` exists. It must not sit inside the existing `Path(job["worktree"]).exists()` condition.
4. A failure in the scratch cleanup never blocks or fails the move. The git calls use `check=False`, and an `OSError` from the delete is caught. The job still reaches `merged`/`rejected`, and its event is still recorded.
5. The main worktree's removal (`git worktree remove --force` with its current checked behaviour) and `git branch -D` stay as they are.
6. Non-terminal moves (`needs-human`, `approved` and the rest) do no scratch cleanup.
7. In `.claude/agents/reviewer-mutant.md`, in `## Where you work`, before the `git worktree add --detach .worktrees/<job-id>-mutant <branch>` line, add the clear-a-leftover commands, run from `<main checkout>`. They are `git worktree remove --force .worktrees/<job-id>-mutant` with its failure ignored (e.g. `|| true`), then `rm -rf .worktrees/<job-id>-mutant` to delete the folder if it is still there, then `git worktree prune`. A short line says why: a rerun after a crash starts clean, even when git no longer tracks the leftover folder. The step 7b paragraph and the end-of-review removal stay unchanged.
8. The same in `.claude/agents/reviewer-adversarial.md`, with `.worktrees/<job-id>-adversarial`.
9. New tests in `tests/test_cmd_advance.py`, driving `job advance` through the CLI. The scratch worktrees are real git worktrees made with `git worktree add` in the test repo.
   a. A job with both `-mutant` and `-adversarial` scratch worktrees, moved to `merged`, leaves neither folder, and `git worktree list` names neither.
   b. The same for a move to `rejected`.
   c. With the job's main worktree already gone (never made, or removed before the move), both scratch worktrees are still removed by a move to a terminal stage.
   d. A plain `.worktrees/<job-id>-mutant` folder that git doesn't track as a worktree is deleted by the move.
   e. A sibling `.worktrees/<job-id>-manual` folder (made by hand, or as a git worktree) survives the move with its contents.
10. New tests in `tests/test_agent_reviewers.py`. In both briefs' `## Where you work`, they find `git worktree remove --force .worktrees/<job-id>-<lens>`, the folder delete (`rm -rf .worktrees/<job-id>-<lens>`) and `git worktree prune`. All three come before the `git worktree add --detach .worktrees/<job-id>-<lens> <branch>` line, in that order. The existing end-of-review remove after the add doesn't satisfy the check.
11. In `docs/mutant-workflow/PLAN.md`, mark row 7a's Status `done <date> (#<PR>)`, in the format of row 7b. Change no other row.
12. Add a dated entry for step 7a at the end of `docs/mutant-workflow/DEVLOG.md`, in the format of the step 7b entry. It says what changed in `advance` and the two briefs, and what the new tests check.
13. Add a line to `CHANGELOG.md` under `## Unreleased` → `### Fixed` with the PLAN "Docs to update" text for 7a: a job that ends removes the mutant and adversarial reviewers' scratch worktrees, and each reviewer clears a leftover one before it starts. Link the PR like the neighbouring entries.

## Files
- factory/lib/stages/machine.py
- .claude/agents/reviewer-mutant.md
- .claude/agents/reviewer-adversarial.md
- tests/test_cmd_advance.py
- tests/test_agent_reviewers.py
- docs/mutant-workflow/PLAN.md
- docs/mutant-workflow/DEVLOG.md
- CHANGELOG.md

## Docs brief
none

## Acceptance criteria
1. [build] Moving a job with `-mutant` and `-adversarial` scratch worktrees to `merged` leaves neither folder under `.worktrees/`, and `git worktree list` names neither. Verify: `python3 tests/run.py tests/test_cmd_advance.py` passes, including the new merged test.
2. [build] The same holds for a move to `rejected`. Verify: `python3 tests/run.py tests/test_cmd_advance.py` passes, including the new rejected test.
3. [build] With the job's main worktree already gone, a terminal move still removes both scratch worktrees. Verify: the new missing-main-worktree test in `tests/test_cmd_advance.py` passes.
4. [build] A plain, untracked `.worktrees/<job-id>-mutant` folder is deleted by a terminal move. Verify: the new untracked-folder test in `tests/test_cmd_advance.py` passes.
5. [build] A sibling `.worktrees/<job-id>-manual` folder survives a terminal move. Verify: the new sibling test in `tests/test_cmd_advance.py` passes.
6. [build] The suffixes come from one tuple, and the cleanup uses no glob. Verify: `grep -n '"-mutant", "-adversarial"' factory/lib/stages/machine.py` shows one tuple, and `grep -rn 'glob\|iterdir\|listdir' factory/lib/stages/machine.py` shows no match in the cleanup.
7. [build] Scratch cleanup can't fail the move: the git calls use `check=False` and the delete's `OSError` is caught. Verify: read the cleanup in `advance()` in `factory/lib/stages/machine.py`.
8. [build] Both briefs clear a leftover (remove, folder delete, prune) before their add line. Verify: `python3 tests/run.py tests/test_agent_reviewers.py` passes, including the new ordering tests, and `.claude/agents/reviewer-mutant.md` and `.claude/agents/reviewer-adversarial.md` show the three commands above the `git worktree add` line.
9. [build] Row 7a in `docs/mutant-workflow/PLAN.md` reads `done ... (#<PR>)`, and `docs/mutant-workflow/DEVLOG.md` ends with a step 7a entry. Verify: `grep -n '| MUT | 7a |' docs/mutant-workflow/PLAN.md` and `tail -20 docs/mutant-workflow/DEVLOG.md`.
10. [build] `CHANGELOG.md` has the 7a line under `## Unreleased` → `### Fixed`. Verify: `grep -n 'scratch worktrees' CHANGELOG.md`.

## Out of scope
- Scratch cleanup on non-terminal moves (`needs-human`, `approved`, any other).
- Any sweep of other folders under `.worktrees/`, or any glob/prefix match on job-id siblings.
- Changing the reviewers' end-of-review removal lines (including the adversarial one's missing `cd <main checkout> &&`), or the step 7b scratch-folder paragraph.
- Changing the main worktree's removal or the branch delete, e.g. making the main removal `check=False`.
- A new config key for the suffixes, or reading them from `factory/config.json`.
- Cleaning scratch worktrees of jobs that already ended before this change (proposal: a one-off `git worktree list` check by the owner).
- Any edit to `factory/config.json` or other protected paths.

## Assumptions
- The tuple lives in `factory/lib/stages/machine.py`, its only user. The issue only says "in `factory/lib`", and a new module would add a moving part.
- `git worktree prune` runs on every terminal move, not only when a scratch folder existed. It also clears a stale entry whose folder is already gone, and prune never deletes folders, so the owner's sibling worktrees stay.
- Scratch cleanup runs before or after the main worktree block, the builder's choice, as long as it doesn't depend on that block. If the checked main removal raises, the move fails as it does today.
- A symlink at a scratch path is unlinked, never followed. This keeps the delete to the exact path and makes it safe against a planted link.
- The briefs use `rm -rf` for the folder delete. The reviewers already run Bash, and the path is the brief's own fixed scratch path.
- The CHANGELOG entry goes under `### Fixed`, because intake typed the job a fix.
