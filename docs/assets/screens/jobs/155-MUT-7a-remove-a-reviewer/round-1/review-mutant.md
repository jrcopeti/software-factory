VERDICT: CHANGES

## Summary
- Reviewed fe808ee0a3b4788f649145d03a959e4b52aaba92
- Static pass: the tests cover the happy paths (merged, rejected, main worktree gone, untracked folder, sibling survives). Nothing tests the failure-tolerance requirement (4), the non-terminal case (6), the symlink case (2), or the stale-entry prune.
- Ran 10 mutants on `factory/lib/stages/machine.py`. 4 were killed and 6 survived. 2 of the survivors are equivalent given the later prune (see Notes). The other 4 are findings.
- A PASS covers only the mutants listed below.

## Findings
1. [build] [SURVIVED] A non-terminal move also wipes the reviewers' scratch worktrees. Mutant: factory/lib/stages/machine.py:86, `if stage in TERMINAL:` → `if True:`. Input: a job with `.worktrees/<id>-mutant` and `.worktrees/<id>-adversarial` present, moved to `needs-human` (or `approved`). Wrong output it allows: both scratch worktrees are deleted, including one a reviewer may still be using, on a move that is not the end of the job (Requirement 6).
   Assert: after a `job advance <id> needs-human` with both scratch worktrees present, both folders still exist and `git worktree list` still names them.
2. [build] [SURVIVED] A failed delete can fail the terminal move. Mutant: factory/lib/stages/machine.py:106, `except OSError:` → `except ValueError:`. Input: a terminal move where deleting `.worktrees/<id>-mutant` raises `OSError`, for example a read-only subfolder or a file the user can't delete. Wrong output it allows: `job advance <id> merged` crashes, the job stays in its old stage and no event is recorded (Requirement 4).
   Assert: when the scratch folder can't be deleted (e.g. a subfolder with mode 0o500 holding a file), `job advance <id> merged` still exits 0 and the job's stage is `merged`.
3. [build] [SURVIVED] A symlink at a scratch path is left in place. Mutant: factory/lib/stages/machine.py:102, `if path.is_symlink():` → `if False:`. Input: `.worktrees/<id>-mutant` is a symlink to a folder outside `.worktrees/` (or a dangling link). Wrong output it allows: `shutil.rmtree` refuses the link, the `OSError` is swallowed and the link survives the move. Requirement 2 says it is unlinked.
   Assert: after a terminal move, a symlink at `.worktrees/<id>-mutant` is gone, and the folder it pointed to still exists with its contents.
4. [build] [SURVIVED] A stale scratch entry stays registered with git. Mutant: factory/lib/stages/machine.py:108, `run(["git", "worktree", "prune"], check=False)` → `pass`. Input: a `-mutant` scratch worktree made with `git worktree add` whose folder was then deleted by hand (as after a crash), then a terminal move. Wrong output it allows: `git worktree list` still names `<id>-mutant` after the job ends, and the reviewer's next `git worktree add` at that path can fail with "missing but already registered worktree".
   Assert: after a terminal move, a scratch worktree whose folder was already gone is no longer listed by `git worktree list --porcelain`.

## Mutants
- factory/lib/stages/machine.py:86: `if stage in TERMINAL:` → `if True:`. Tests: `python3 -m unittest tests.test_cmd_advance`. survived
- factory/lib/stages/machine.py:86: `if stage in TERMINAL:` → `if stage in TERMINAL and Path(job["worktree"]).exists():`. Tests: `python3 -m unittest tests.test_cmd_advance`. killed (5 failures)
- factory/lib/stages/machine.py:99: `if path.exists() or path.is_symlink():` → `if path.is_symlink():`. Tests: `python3 -m unittest tests.test_cmd_advance`. survived (equivalent, see Notes)
- factory/lib/stages/machine.py:100: `run(["git", "worktree", "remove", "--force", str(path)], check=False)` → `pass`. Tests: `python3 -m unittest tests.test_cmd_advance`. survived (equivalent, see Notes)
- factory/lib/stages/machine.py:102: `if path.is_symlink():` → `if False:`. Tests: `python3 -m unittest tests.test_cmd_advance`. survived
- factory/lib/stages/machine.py:104: `elif path.exists():` → `elif False:`. Tests: `python3 -m unittest tests.test_cmd_advance`. killed (1 failure)
- factory/lib/stages/machine.py:106: `except OSError:` → `except ValueError:`. Tests: `python3 -m unittest tests.test_cmd_advance`. survived
- factory/lib/stages/machine.py:108: `run(["git", "worktree", "prune"], check=False)` → `pass`. Tests: `python3 -m unittest tests.test_cmd_advance`. survived
- factory/lib/stages/machine.py:98: `f"{job['id']}{suffix}"` → `f"{job['id']}"`. Tests: `python3 -m unittest tests.test_cmd_advance`. killed (5 failures)
- factory/lib/stages/machine.py:31: `("-mutant", "-adversarial")` → `("-mutant",)`. Tests: `python3 -m unittest tests.test_cmd_advance`. killed (4 failures)

## Judged claims
None.

## Notes
- The line 99 and line 100 survivors look equivalent. When `git worktree remove` is skipped, `shutil.rmtree` deletes the folder and the later `git worktree prune` clears the registration and its admin folder, so the outcome on disk and in `git worktree list` is the same. I found no input that tells them apart: a locked worktree defeats both a single `--force` remove and prune. Neither is listed as a finding. Once finding 4's test exists, these two stay equivalent only because prune runs after them.
- Rating 4: `ScratchLeftoverTest` in `tests/test_agent_reviewers.py` checks that the commands come in order in the brief's text. It finds `git worktree prune` anywhere before the add, so a prune in another sentence would satisfy it. This is a static text check of a prompt, and I planted no mutant there.
- Rating 3: nothing checks that the git calls run with `check=False`. A `ToolFailed` from them would fail the move, but no test makes git fail. This falls under finding 2's area.

## Where I ran
- Worktree: .worktrees/155-MUT-7a-remove-a-reviewer-mutant
- Ran: `python3 -m unittest tests.test_cmd_advance tests.test_agent_reviewers` on the unmutated tree → 65 tests OK
- Ran: 10 mutants, one at a time, each with `python3 -m unittest tests.test_cmd_advance`, restoring the file after each → 4 killed, 6 survived. The final `git status --porcelain` was empty.
- No mutant: .claude/agents/reviewer-mutant.md → Markdown prompt, static pass only
- No mutant: .claude/agents/reviewer-adversarial.md → Markdown prompt, static pass only
- No mutant: tests/test_cmd_advance.py, tests/test_agent_reviewers.py → test files, I mutated the code they exercise
- No mutant: docs/mutant-workflow/PLAN.md, docs/mutant-workflow/DEVLOG.md, CHANGELOG.md → Markdown, static pass only
