VERDICT: PASS

## Summary
- I reran my round-2 finding, a locked scratch worktree, against the round-3 `git worktree unlock`. It passes now, in `advance` and in both briefs. That holds whether the worktree was locked with or without a reason, and with dirty or untracked files in it.
- I reran the round-1 and round-2 attacks: a symlink to a sibling worktree, a symlink to a folder outside `.worktrees`, and a regular file at the scratch path. All of them hold.
- New attacks this round: a locked entry whose folder is already gone, a locked sibling worktree, and the briefs' leftover lines run by hand against five leftover shapes. Only one gap showed up. When a locked entry's folder is already gone, `advance` leaves it listed, because it unlocks only when the path exists. I can't see any factory path that produces this state, and an ended job's id is never reused, so the leftover entry has no effect. I record it under "Hunted" and not as a finding (see below).
- The spec has acceptance criteria (10). The changed behaviour meets each one I could test.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- Round-2 rerun, locked scratch worktree: `test_locked_r2` locks `-mutant` with reason `initializing` and `-adversarial` with no reason, then moves to `merged`. Both folders are gone and `git worktree list` names neither. PASS.
- Round-1 rerun, symlink: `test_symlinked_scratch_path_does_not_remove_its_target` moves to `rejected`. The link is unlinked, the target worktree keeps `work.txt`, and the target stays listed. PASS. A symlink to a plain folder outside `.worktrees` also keeps its `keep.txt`. PASS.
- A regular file at the scratch path: `git worktree unlock` and `git worktree remove` fail with `check=False`, `rmtree` raises `NotADirectoryError` (an `OSError`, so it is caught), and the move succeeds. PASS.
- A locked scratch worktree with dirty and untracked files, moved to `rejected`: removed. PASS.
- A locked sibling `.worktrees/<id>-manual-git`: it stays listed and stays `locked mine`. The unlock is aimed at the exact path only, and `prune` skips the sibling. PASS.
- A locked entry whose folder was already deleted (`test_locked_entry_whose_folder_is_gone`): this FAILS. After the move, `git worktree list` still shows `.worktrees/<id>-mutant ... locked initializing`. The cause is `factory/lib/stages/machine.py` `remove_scratch`, where `elif path.exists():` guards the unlock. With no folder there is no unlock, and `prune` skips a locked entry. I don't count it as a finding, for three reasons:
  - Requirement 2 says to act only "when that path exists".
  - Nothing in the factory makes this state. A crash during the add leaves the folder in place, which the unlock covers. The briefs unlock in their `else` branch whether the folder exists or not. That leaves only a person deleting a locked worktree's folder by hand.
  - The ended job's id is never reused, so the entry blocks nothing.
  If the owner wants `git worktree list` clean even then, the fix is to run the unlock whenever the path is not a symlink.
- The briefs' leftover lines, run by hand in a throwaway repo, each followed by `git worktree add --detach`. The cases were: locked with the folder present, locked with the folder missing, a symlink to an outside folder (its `k` file survives), a plain untracked folder, and locked with dirty files. Every `add` exited 0.
- Order in `advance`: the scratch cleanup runs after the checked main-worktree removal. If that removal raises, the scratch cleanup is skipped, but the move also fails as it does today, which the spec's Assumptions allow. Non-terminal moves do no cleanup (the builder's test passes).
- Job-id overlap and path escape: ids are `<NNN>-<slug>` with `[a-z0-9-]`, so no `/` or `..` can get in, and no id can equal another job's `<id>-mutant`.

## Where I ran
- Worktree: .worktrees/155-MUT-7a-remove-a-reviewer-adversarial
- Ran: `python3 -m unittest tests.test_adv_scratch_r3` → 29 tests (my 7 plus the 22 inherited from `ScratchCleanupTest`). 28 pass. `test_locked_entry_whose_folder_is_gone` fails, and I record it under "Hunted" as outside the spec, not as a finding. The test file `tests/test_adv_scratch_r3.py` subclasses `tests.test_cmd_advance.ScratchCleanupTest`. The failing test is:
  ```python
  def test_locked_entry_whose_folder_is_gone(self):
      path = self.scratch("mutant")
      self.git("worktree", "lock", "--reason", "initializing", path)
      shutil.rmtree(path)
      self.end("merged")
      self.assert_gone(path)
  ```
- Ran: the briefs' leftover lines (symlink guard, unlock, remove `|| true`, `rm -rf`, prune), then `git worktree add`, by hand in a throwaway repo in the scratch git folder, for 5 leftover shapes → every `add` exited 0
- Ran: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers` → 71 tests OK
- No test: `docs/mutant-workflow/PLAN.md`, `docs/mutant-workflow/DEVLOG.md`, `CHANGELOG.md` → docs only, no behaviour to break
