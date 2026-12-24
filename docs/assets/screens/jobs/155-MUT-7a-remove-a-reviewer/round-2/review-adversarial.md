VERDICT: CHANGES

## Summary
- Reran the round-1 symlink test against the fix. It passes now: the link is unlinked, and the target worktree and its files survive. A symlink to a plain folder also keeps its contents.
- Attacked `remove_scratch()` again with a locked scratch worktree, a regular file at the scratch path, read-only folders, and a sibling or overlapping job id. I also attacked the new symlink guard in both briefs.
- One gap is left, and I list it as REASONED because no criterion decides it. A scratch worktree still locked `initializing` (git writes that lock during `git worktree add`, so a crash during the add leaves it) survives both cleanups. On a terminal move, `advance` deletes the folder but leaves the locked entry in `git worktree list`. In a brief, the rerun's `git worktree add` fails with exit 128, which is the very "rerun after a crash" case the new brief text promises to handle.
- Everything else held.

## Caused by this change
1. [build] [REASONED] A locked scratch worktree is neither removed by the terminal move nor cleared by the briefs' leftover lines. Where: `factory/lib/stages/machine.py` `remove_scratch`, the line `run(["git", "worktree", "remove", "--force", str(path)], check=False)`, followed by `git worktree prune`. Also the new first three lines of the bash block in `.claude/agents/reviewer-mutant.md` and `.claude/agents/reviewer-adversarial.md`, `## Where you work`.
   Why: a single `--force` refuses a locked worktree ("use 'remove -f -f' to override or unlock first"), and `prune` skips locked entries. Then `rmtree` or `rm -rf` deletes the folder and leaves a "missing but locked" entry behind. `git worktree add` writes a `locked` file with the reason `initializing` and deletes it only when the add finishes. So if a reviewer is killed during its add, the leftover is exactly this locked kind.
   Test (`tests/test_adv_scratch_symlink.py` in the scratch worktree; it subclasses the builder's `ScratchCleanupTest` and uses its `scratch`, `end` and `assert_gone`):
   ```python
   def test_locked_scratch_worktree_is_removed(self):
       # A crash during `git worktree add` leaves a worktree locked "initializing".
       paths = self.scratch("mutant"), self.scratch("adversarial")
       self.git("worktree", "lock", "--reason", "initializing", paths[0])
       self.end("merged")
       self.assert_gone(*paths)
   ```
   Command: `python3 -m unittest tests.test_adv_scratch_symlink`. Result: FAIL, with `'001-add-dark-mode-mutant' unexpectedly found in ... worktree .../.worktrees/001-add-dark-mode-mutant ... locked initializing`. The move itself succeeds.
   I also ran the brief's lines by hand in a throwaway repo under the scratch git folder: a locked `.worktrees/J-mutant`, then the brief's guard/remove, `rm -rf`, `prune` and `add`. The remove failed and was ignored by `|| true`. Then `add` failed with exit 128: "'.worktrees/J-mutant' is a missing but locked worktree; use 'add -f -f' to override, or 'unlock' and 'prune' or 'remove' to clear".
   Not proved because: requirement 2 and requirement 7 themselves prescribe a single `--force`. AC1 doesn't say whether a locked scratch worktree counts. My expected value (gone) is my own reading, not the spec's.
   Check: decide whether a crash during the add is in scope. If it is, the fix is small: `git worktree remove -f -f` (or `git worktree unlock <path>` first), both in `remove_scratch` and in each brief's leftover line. Damage if left: an ended job keeps a stale locked entry in `.git/worktrees` forever, and a reviewer rerun after a crash during the add stalls on its first command. The window is the few seconds of the checkout, so this is unlikely but real.

## Found, not caused by this change
None.

## Hunted, nothing broke
- Round-1 finding, rerun: `test_symlinked_scratch_path_does_not_remove_its_target` now passes. The link is unlinked and the target worktree, its `work.txt` and its `git worktree list` entry survive.
- A symlink to a plain folder outside `.worktrees` (move to `rejected`): the link goes and the target's `keep.txt` survives.
- Brief guard: `if [ -L path ]; then rm path` deletes only the link (no trailing slash, so `rm -rf` never descends into a link), and `rm -rf` on the link path afterwards is a no-op.
- A regular file at the scratch path: `git worktree remove` fails with `check=False`, `rmtree` raises `NotADirectoryError`, which is caught, and the move succeeds.
- Job id overlap: ids are `<NNN>-<slug>` with a unique number and a `[a-z0-9-]` slug, so no job's id can equal another job's `<id>-mutant` or `<id>-adversarial`, and no `..` or `/` can reach the path.
- `REPO` is the checkout that holds `factory/`, the same base that `cmd_create` uses for the main worktree path, so the scratch paths match the briefs' `<main checkout>/.worktrees/...`.
- The builder's suite, `tests.test_cmd_advance` and `tests.test_agent_reviewers`, passes: 69 tests OK. Those tests cover the non-terminal move, the failed delete, the stale-entry prune and the brief ordering.

## Where I ran
- Worktree: .worktrees/155-MUT-7a-remove-a-reviewer-adversarial
- Ran: `python3 -m unittest tests.test_adv_scratch_symlink` → 13 tests. My round-1 symlink test, the folder-symlink test, the regular-file test and the inherited builder tests pass. `test_locked_scratch_worktree_is_removed` FAILS (the locked entry stays listed).
- Ran: the brief's leftover lines by hand against a locked `.worktrees/J-mutant` in a throwaway repo in the scratch git folder → `git worktree add` exit 128, "missing but locked worktree"
- Ran: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers` → 69 tests OK
- No test: `docs/mutant-workflow/PLAN.md`, `docs/mutant-workflow/DEVLOG.md`, `CHANGELOG.md` → docs only, no behaviour to break
