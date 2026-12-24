VERDICT: CHANGES

## Summary
- Attacked `remove_scratch()` in `factory/lib/stages/machine.py`: symlinks, untracked folders, a missing main worktree, siblings, non-terminal moves and the failure paths.
- Attacked the new leftover-clearing lines in both reviewer briefs and the ordering test.
- Broke one thing. A symlink at a scratch path is followed: `git worktree remove --force <link>` deletes the worktree the link points to, uncommitted files included. Requirement 2 says a symlink is "unlinked and never followed".
- Everything else held: exact paths only, the sibling survives, cleanup runs without the main worktree, and failures don't block the move.

## Caused by this change
1. [build] [PROVED] A symlinked scratch path makes the terminal move delete the link's target worktree. Where: `factory/lib/stages/machine.py`, `remove_scratch`: `if path.exists() or path.is_symlink(): run(["git", "worktree", "remove", "--force", str(path)], check=False)`. git resolves the symlink, so it removes the real worktree behind it, with `--force` throwing away its uncommitted work. The unlink only runs after that. The same flaw is in both briefs' new first line, `git worktree remove --force .worktrees/<job-id>-<lens> || true`, which runs before the `rm -rf`. (Requirement 2 asks for the git call on a symlink and also says "never followed", so the spec contradicts itself. The fix is to unlink a symlink without calling git, and to skip the git remove in the briefs when the path is a link, e.g. `[ -L … ] && rm …`.)
   Test (`tests/test_adv_scratch_symlink.py` in the scratch worktree):
   ```python
   import unittest

   from tests.test_cmd_advance import BRANCH, JOB, ScratchCleanupTest


   class SymlinkScratchTest(ScratchCleanupTest):
       """A symlink at a scratch path is unlinked and never followed (spec, requirement 2)."""

       def test_symlinked_scratch_path_does_not_remove_its_target(self):
           target = self.repo / ".worktrees" / f"{JOB}-manual-git"
           self.git("worktree", "add", "-q", "--detach", target, "origin/main")
           (target / "work.txt").write_text("mine\n")
           link = self.repo / ".worktrees" / f"{JOB}-mutant"
           link.symlink_to(target)
           self.end("merged")
           self.assertFalse(link.is_symlink())
           self.assertTrue((target / "work.txt").exists(), "the link's target worktree was deleted")
           self.assertIn(str(target.resolve()), self.git("worktree", "list", "--porcelain"))


   del ScratchCleanupTest

   if __name__ == "__main__":
       unittest.main()
   ```
   Command: `python3 -m unittest tests.test_adv_scratch_symlink -v`.
   Input: `.worktrees/<job>-mutant` is a symlink to a sibling git worktree `.worktrees/<job>-manual-git` that holds an uncommitted `work.txt`, and the job moves to `merged`.
   Expected (requirement 2, and its assumption "safe against a planted link"): the link is unlinked, and the target worktree and its files survive.
   Actual: `AssertionError: False is not true : the link's target worktree was deleted`. The target's folder and its `git worktree list` entry are both gone. A standalone git check confirms it: `git worktree remove --force .worktrees/J-mutant` with `J-mutant -> other` exits 0, removes `other` and leaves the link in place.
   Damage: a link planted or left at a scratch path (an agent with Bash can make one) makes a job's merge or reject silently destroy another worktree, such as another running job's or the owner's, along with its uncommitted work. Base `origin/main` has no scratch cleanup, so nothing there touches this path: this change caused it.

## Found, not caused by this change
None.

## Hunted, nothing broke
- Exact path only: no glob or listing is used. A `-manual` plain folder and a `-manual-git` worktree both survive (the builder's test, rerun as a subclass, passed).
- The main worktree is never made: both scratch worktrees still go for `merged` and `rejected`.
- An untracked plain `-mutant` folder with nested contents is deleted by `rmtree`.
- A dangling symlink: `is_symlink()` catches it, the git call fails with `check=False`, and the unlink runs. No crash.
- A non-terminal move: `remove_scratch` is called only under `if stage in TERMINAL`, after the main worktree block, so it never runs for `needs-human` or `approved`. If the checked main removal raises, the move fails as it does today (the spec allows this).
- `run(..., check=False)` never raises on a non-zero exit, and the `OSError` from `unlink` or `rmtree` is caught. A regular file at the scratch path makes `rmtree` raise `NotADirectoryError`, which is caught and leaves the file, but the move still succeeds.
- Brief ordering test: remove, `rm -rf` and prune come before the add in both briefs. The end-of-review remove after the add can't satisfy it, because the search is sliced to before the add.
- `git worktree prune` from the main checkout: git's "initializing" lock on a worktree being added stops a concurrent prune from dropping another reviewer's new worktree. No credible damage found.

## Where I ran
- Worktree: .worktrees/155-MUT-7a-remove-a-reviewer-adversarial
- Ran: `python3 -m unittest tests.test_adv_scratch_symlink -v` → 5 inherited builder tests OK, the symlink test FAILED (target worktree deleted)
- Ran: a standalone git check in the scratch git folder, `git worktree remove --force .worktrees/J-mutant` with `J-mutant -> other` → exit 0, `other` removed, link left behind
- Ran: `python3 -m unittest tests.test_agent_reviewers.ScratchLeftoverTest` → OK
- No test: `.claude/agents/reviewer-mutant.md`, `.claude/agents/reviewer-adversarial.md` → prose that agents run. The symlink flaw in their first line is the same git behaviour proved above.
- No test: `docs/mutant-workflow/PLAN.md`, `docs/mutant-workflow/DEVLOG.md`, `CHANGELOG.md` → docs only, no behaviour to break
