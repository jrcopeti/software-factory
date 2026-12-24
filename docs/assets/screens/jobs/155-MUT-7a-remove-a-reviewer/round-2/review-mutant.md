VERDICT: CHANGES

## Summary
- Reviewed b65c51dd03001e3dcf870921bcc95591a087ed65
- All 4 survivors from round 1 were replanted on the same lines (now 86, 107, 101 and 109) and are killed by the round 2 tests.
- 7 new mutants on lines changed since fe808ee or near them in `remove_scratch`: 5 killed, 2 survived. One survivor is equivalent (see Notes). The other is a finding: no test covers a dangling symlink at a scratch path.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] A dangling symlink at a scratch path survives the job's end. Mutant: factory/lib/stages/machine.py:101, `if path.is_symlink():` → `if path.is_symlink() and path.exists():`. Input: `.worktrees/<id>-mutant` is a symlink whose target no longer exists (for example a link to a folder that was deleted), then `job advance <id> merged`. Wrong output it allows: the link stays on disk after the terminal move. Requirement 2 says a path that "exists (or is a symlink)" is cleared and a symlink is unlinked. The only symlink test, `test_symlink_is_unlinked_and_its_target_kept`, points at a live target, so it can't tell "any symlink" apart from "a symlink to something that exists".
   Assert: after a terminal move, a dangling symlink at `.worktrees/<id>-mutant` is gone (`os.path.lexists` is false) and the move succeeds.

## Mutants
- factory/lib/stages/machine.py:86 (round 1 replant): `if stage in TERMINAL:` → `if True:`. Tests: `python3 -m unittest tests.test_cmd_advance.ScratchCleanupTest`. killed
- factory/lib/stages/machine.py:107 (round 1 replant): `except OSError:` → `except ValueError:`. Tests: same. killed
- factory/lib/stages/machine.py:101 (round 1 replant): `if path.is_symlink():` → `if False:`. Tests: same. killed
- factory/lib/stages/machine.py:109 (round 1 replant): `run(["git", "worktree", "prune"], check=False)` → `pass`. Tests: same. killed
- factory/lib/stages/machine.py:102: `path.unlink()` → `pass`. Tests: same. killed
- factory/lib/stages/machine.py:104: `run(["git", "worktree", "remove", "--force", str(path)], check=False)` → `pass`. Tests: same. survived (equivalent, see Notes)
- factory/lib/stages/machine.py:105: `if path.exists():` → `if False:`. Tests: same. killed
- factory/lib/stages/machine.py:103: `elif path.exists():` → `elif False:`. Tests: same. killed (5 failures)
- factory/lib/stages/machine.py:101: `if path.is_symlink():` → `if path.is_symlink() and path.exists():`. Tests: same. survived
- factory/lib/stages/machine.py:31: `("-mutant", "-adversarial")` → `("-adversarial",)`. Tests: same. killed (6 failures)
- factory/lib/stages/machine.py:99: `f"{job['id']}{suffix}"` → `f"{job['id']}{suffix}x"`. Tests: same. killed (6 failures)

## Judged claims
None. `build.md` has no `## Equivalent claims` section.

## Notes
- The line 104 survivor (skip `git worktree remove`) is equivalent, as it was in round 1 on the old line 100. `shutil.rmtree` then deletes the folder, and the `git worktree prune` that follows clears the registration, so the result on disk and in `git worktree list` is the same. A locked worktree defeats both paths, so it doesn't tell them apart. It is not a finding.
- Rating 4 (carried from round 1): `ScratchLeftoverTest` checks the order of the brief's commands as text only. A `git worktree prune` anywhere before the add line satisfies it. This is a prompt, so it got the static pass only.
- Rating 3: nothing makes the cleanup's git calls fail, so nothing checks that `check=False` keeps a `ToolFailed` from failing the move. The failed-delete test covers the `OSError` side only.

## Where I ran
- Worktree: .worktrees/155-MUT-7a-remove-a-reviewer-mutant
- Ran: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers` on the unmutated tree at b65c51d → 69 tests OK
- Ran: 4 replants and 7 new mutants, one at a time, each with `python3 -m unittest tests.test_cmd_advance.ScratchCleanupTest`, restoring the file after each → 9 killed, 2 survived. The final `git status --porcelain` was empty.
- Ran: `pathlib.Path(<dangling link>).is_symlink(), .exists()` → `True False`, which confirms the finding's input reaches the mutated branch differently
- No mutant: .claude/agents/reviewer-mutant.md, .claude/agents/reviewer-adversarial.md → Markdown prompts, static pass only
- No mutant: tests/test_cmd_advance.py, tests/test_agent_reviewers.py → test files; I mutated the code they exercise
- No mutant: docs/mutant-workflow/PLAN.md, docs/mutant-workflow/DEVLOG.md, CHANGELOG.md → Markdown, static pass only
