VERDICT: PASS

## Summary
- Reviewed ce3b9e6cc27c18ca76022a42fd5449bd1b5dc86c
- The round 2 survivor (`is_symlink()` → `is_symlink() and path.exists()`) was replanted on line 101, and the new `test_dangling_symlink_is_unlinked` kills it.
- 5 new mutants on the round 3 unlock line and its neighbours in `remove_scratch`: 4 killed, 1 survived. The survivor (prune made checked) has no input in the test harness that makes prune fail, so it goes under Notes (rating 3) and is not a finding.
- The static pass found one gap rated 5: a locked worktree whose folder is already gone is never unlocked by `advance`. It is under Notes.
- A PASS covers only the mutants listed below.

## Findings
None.

## Mutants
- factory/lib/stages/machine.py:101 (round 2 replant): `if path.is_symlink():` → `if path.is_symlink() and path.exists():`. Tests: `python3 -m unittest tests.test_cmd_advance.ScratchCleanupTest`. killed (1 failure)
- factory/lib/stages/machine.py:105: `run(["git", "worktree", "unlock", str(path)], check=False)` → `pass`. Tests: same. killed (1 failure)
- factory/lib/stages/machine.py:105: unlock `check=False` → default `check=True`. Tests: same. killed (8 failures)
- factory/lib/stages/machine.py:105: unlock call → `None` (call skipped behind `if False`). Tests: same. killed (1 failure)
- factory/lib/stages/machine.py:106: remove `check=False` → default `check=True`. Tests: same. killed (2 failures)
- factory/lib/stages/machine.py:111: `run(["git", "worktree", "prune"], check=False)` → `run(["git", "worktree", "prune"])`. Tests: same. survived

## Judged claims
None. `build.md` has no `## Equivalent claims` section.

## Notes
- Rating 5: `advance` unlocks only when the scratch folder still exists (`elif path.exists():`, line 103). When a crash left the worktree locked and the folder was deleted later, nothing unlocks it, and `git worktree prune` skips a locked entry. I checked this in a throwaway repo: after lock, `rm -rf` of the folder, then prune, `git worktree list` still shows the entry as `locked`, and a new `git worktree add` at that path fails. The job has ended, so a reviewer rerun for it is unlikely. The briefs run unlock in their `else` branch whether or not the folder exists, so they clear it. No test covers a locked stale entry. A test could assert that after a terminal move, `git worktree list` doesn't name a locked scratch entry whose folder is gone.
- Rating 3 (carried from round 2): nothing makes `git worktree prune` exit non-zero, so nothing checks that its `check=False` keeps a `ToolFailed` from failing the move. That is why the line 111 mutant survived. Unlock and remove do fail in the tests (on an unlocked worktree, or on a locked one), so their `check=False` is covered.
- Rating 4 (carried): `ScratchLeftoverTest` checks the brief commands' order as text only. A `git worktree prune` anywhere before the add line satisfies it. The briefs are prompts, so they got the static pass only.

## Where I ran
- Worktree: .worktrees/155-MUT-7a-remove-a-reviewer-mutant
- Ran: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers` on the unmutated tree at ce3b9e6 → 71 tests OK
- Ran: 1 replant and 5 new mutants, one at a time, each with `python3 -m unittest tests.test_cmd_advance.ScratchCleanupTest`, restoring the file after each → 5 killed, 1 survived. The final `git status --porcelain` was empty.
- Ran: lock, then `rm -rf` the folder, then `git worktree prune` and `git worktree list` in a throwaway repo under the scratch git folder → entry still listed as `locked`, and the following `git worktree add` was refused
- No mutant: .claude/agents/reviewer-mutant.md, .claude/agents/reviewer-adversarial.md → Markdown prompts, static pass only
- No mutant: tests/test_cmd_advance.py, tests/test_agent_reviewers.py → test files; I mutated the code they exercise
- No mutant: docs/mutant-workflow/PLAN.md, docs/mutant-workflow/DEVLOG.md, CHANGELOG.md → Markdown, static pass only
