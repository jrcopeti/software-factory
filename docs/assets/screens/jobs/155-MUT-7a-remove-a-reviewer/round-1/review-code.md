VERDICT: PASS

## Summary
- `advance()` now calls a small `remove_scratch(job)` on every terminal move. It works on exact paths from one `SCRATCH_SUFFIXES` tuple, uses `check=False` git calls, catches `OSError` on the delete and runs one prune.
- Both reviewer briefs clear a leftover (remove `|| true`, `rm -rf`, prune) before their `git worktree add`.
- The new CLI-driven tests use real git worktrees and check outcomes on disk and in `git worktree list`. The brief test checks the order of the three commands before the add line.
- The PLAN row, the DEVLOG entry and the CHANGELOG line follow `factory/conventions.md` "Plan and devlog". There are three one-line Conventional Commits and nothing stray.

## Findings
None.

## Judgement calls
None.

## Notes
- `factory/lib/stages/machine.py:7-9`: `from lib.config import REPO` sits in its own group, with a blank line before the other `lib.*` imports. Every other module in `factory/lib` keeps `lib.config` inside the single first-party block. Dropping the blank line would match them.
- `factory/lib/stages/machine.py:86-87`: the second `if stage in TERMINAL:` repeats the line above it. That is acceptable, because the spec requires the cleanup to sit outside the main-worktree `exists()` condition, and a nested block would read no better.
- `remove_scratch`: `except OSError: pass` swallows a failed delete with no trace. The spec asks for this (Req 4). A one-line stderr warning might help the owner find a stuck folder, but that is optional and outside this step.
- A locked scratch worktree would need `--force --force` to be removed. After `rmtree`, `git worktree prune` also skips locked entries, so a stale entry could stay. The reviewers never lock their worktrees, so this is only an edge case.
- `tests/test_cmd_advance.py` `test_scratch_worktrees_go_when_the_main_worktree_is_gone` reuses one job across two subtests. It works because `end()` rewrites the job each time.
