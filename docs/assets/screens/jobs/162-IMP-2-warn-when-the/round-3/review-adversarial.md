VERDICT: CHANGES

## Summary
- The spec has acceptance criteria. I reran all of round 2's attacks, rewritten in a scratch test file because the old scratch worktree is gone. All of them still pass: a tag named like the base, a refspec that skips the base, a base with a slash, a branch named `heads/main`, no `origin` remote, and a base missing on origin. 109 tests in the preflight, brain, skill and config-literal suites pass.
- Round 2's finding (the session keeps the old skill text after a pull) is fixed. I ran the skill's exact `git diff --name-only ORIG_HEAD HEAD -- .claude` after a fast-forward pull, with and without `pull.rebase=true`, and after the second preflight run. Each time it listed the changed `.claude` file.
- New, REASONED, caused by this change: preflight compares local base with `origin/<base>` through an explicit refspec. The skill's `git pull --ff-only` has no arguments, so it pulls the branch's configured upstream, which can be something else. A test shows two outcomes. With no upstream set, the pull fails every time, so the run stops. With an upstream other than `origin/<base>`, the pull fast-forwards unmerged work into local base.
- New, REASONED, caused by this change: the `.claude` check doesn't catch a pull that changes `CLAUDE.md` or `AGENTS.md`. The orchestrator also loads those when the session starts.

## Caused by this change
1. [build] [REASONED] The skill pulls the branch's upstream, but preflight checked `origin/<base>`. Where: `.claude/skills/factory/SKILL.md:295-296` ("run `git pull --ff-only`, then run `factory/bin/preflight` again") and `factory/bin/preflight` `base_check` (fetch `+refs/heads/<base>:refs/remotes/origin/<base>`, then the comparison `refs/heads/<base>...refs/remotes/origin/<base>`). Why: in round 2, preflight moved to an explicit refspec so that it never depends on the clone's remote config. The pull it triggers has no arguments, though, so it still depends on `branch.<base>.remote/merge`. There are two cases.
   (a) No upstream. A repo set up with `git init`, `git remote add origin`, `git push origin main` and no `-u` is common for a new project, and the test harness builds its repo that way too. There, every behind warning leads to a pull that fails with "There is no tracking information for the current branch". The skill then stops the run in every session until the owner sets an upstream by hand. The warning text tells the owner to run that same failing command.
   (b) An upstream other than `origin/<base>`, for example a fork workflow, or local main tracking `origin/dev`. The "safe" pull fast-forwards local base onto that other branch. Local base then holds work that was never merged to the base. The second preflight run shows the result as `diverged`, and the owner has to reset by hand. Meanwhile the main checkout's `factory/bin/*` and agent files come from the unmerged branch.
   Tests (scratch `tests/test_adv_base.py`, inside the harness's `Env` class, with `self.other` a second clone of the bare origin and `self.push` committing in it and pushing `main`):
   ```python
   def test_pull_follows_the_branch_upstream_not_origin_base(self):
       # main tracks origin/dev; dev holds unmerged work on top of main
       self.git("switch", "-q", "-c", "dev", cwd=self.other)
       self.commit(self.other, {"unmerged.txt": "wip\n"}, "unmerged dev work")
       self.git("push", "-q", "origin", "dev", cwd=self.other)
       self.git("switch", "-q", "main", cwd=self.other)
       self.git("fetch", "-q", "origin")
       self.git("branch", "-q", "--set-upstream-to=origin/dev", "main")
       self.push({"merged.txt": "x\n"}, "merged on main")  # origin/main 1 ahead, dev not containing it
       first = self.base(self.preflight())
       self.assertEqual(first, ["warn base: local main is 1 commits behind origin/main; run git pull --ff-only"])
       self.git("pull", "-q", "--ff-only")  # the skill's safe case: on base, clean, only behind
       second = self.base(self.preflight())
       print("\nSECOND RUN:", second, "HEAD has unmerged.txt:", (self.repo / "unmerged.txt").exists())
       self.assertFalse((self.repo / "unmerged.txt").exists(), "pull brought origin/dev's unmerged work into local main")

   def test_pull_with_no_upstream_fails(self):
       self.push({"a.txt": "x\n"})
       self.assertIn("run git pull --ff-only", " ".join(self.base(self.preflight())))
       res = self.run_cmd(["git", "pull", "--ff-only"], cwd=self.repo)
       self.assertEqual(res.returncode, 0, res.stderr)
   ```
   Command: `python3 -m unittest tests.test_adv_base -v`. Results: (b) the first run is `1 commits behind origin/main`. After the pull, local main contains `unmerged.txt`, and the second run prints `local main has diverged from origin/main: 1 commits ahead and 1 behind`. (a) The pull exits 1 with "There is no tracking information for the current branch". On base `origin/main`, both tests fail earlier, because there is no `warn base:` line there at all. The pull is new in this change.
   Not proved because: the spec (req. 8) names the bare command `git pull --ff-only` and fixes the warning text. It doesn't say which ref the pull must bring in. "Pull the same ref preflight compared" is my reading of the step's intent, not a criterion, so the tests only show what happens.
   Check: decide whether the skill should fast-forward to exactly what preflight compared. For example, it could run `git merge --ff-only origin/<base>` after preflight's fetch, or `git pull --ff-only origin <base>`, with the base named through the `base_branch` key. Another option is to make preflight warn when `<base>`'s upstream isn't `origin/<base>`. Either way, the warning text and the skill should name the same command.
2. [build] [REASONED] The new-session check covers only `.claude`, not the project instructions that the session also loaded at its start. Where: `.claude/skills/factory/SKILL.md:297-298` ("If `git diff --name-only ORIG_HEAD HEAD -- .claude` prints anything, the pull changed this skill or an agent that this session loaded before the pull"). Why: the orchestrator's session also loads `CLAUDE.md` (here `@AGENTS.md`) when it starts. A pull that changes only those files passes the check, and the run goes on under the old project rules. The fresh subagents read the new ones. That is the same split between old and new rules that round 3 added this check to prevent. Scratch `test_pull_changing_only_agents_md_is_not_seen` pushes a change to `AGENTS.md` and `CLAUDE.md` only, runs the skill's sequence, and the diff prints nothing (the test passes, which documents the gap).
   Not proved because: what an agent keeps in context can't be run as a test, and no criterion says which files count as "loaded".
   Check: decide whether the pathspec should be `.claude CLAUDE.md AGENTS.md` (or whatever the session loads at its start), and keep the README and CHANGELOG sentences in line with it.

## Found, not caused by this change
1. [REASONED] Local base goes stale again later in a long session (carried over from round 2). Where: `.claude/skills/factory/SKILL.md:289` ("Run `factory/bin/preflight` once per session"). Why: a PR merged during the session, by auto-merge or by the owner, moves `origin/<base>` again. Jobs started after that read old main-checkout files. Not proved because: the once-per-session rule existed before this change, and the spec keeps it. Check: decide whether `/factory run` should run preflight again before each new job.

## Hunted, nothing broke
- Round 2 regressions, all rerun and passing: a tag named `main` prints no branch line. A refspec that skips the base still reports 2 behind. A base `release/1` is fetched, compared and named correctly. A branch named `heads/main` is named as it is. With no `origin` remote, or a base missing on origin, exactly one fetch-failed line prints and the exit code is unchanged.
- The round 3 `.claude` check: after a fast-forward pull, `ORIG_HEAD` is the pre-pull HEAD, and the diff lists `.claude/skills/factory/SKILL.md`. It still works with `pull.rebase=true` set. The second preflight run (fetch and rev-list only) leaves `ORIG_HEAD` alone, so the check gives the same answer before or after that run.
- The force-push case is covered by the builder's new test, and the `+` in the refspec is still there.
- Untracked files that a pull would overwrite make the pull fail, and the skill stops on a failed pull. A force-push between the preflight fetch and the pull makes `--ff-only` fail, and the skill stops the same way.
- `preflight --bogus`: the usage text still holds `warn base:` and the `--offline` sentence.

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-adversarial
- Ran: `python3 -m unittest tests.test_adv_base -v` at 36543b0 (12 scratch tests: 6 round 2 regressions, 4 checks of the `.claude`/`ORIG_HEAD` sequence, 2 upstream attacks) → 10 OK, 2 FAIL (`test_pull_follows_the_branch_upstream_not_origin_base`, `test_pull_with_no_upstream_fails`)
- Ran: the same 2 failing tests on base `origin/main` → both fail at the first assertion (no `warn base:` line exists before this change)
- Ran: `python3 -m unittest tests.test_preflight tests.test_preflight_brain tests.test_skill_factory tests.test_config_literals` → 109 tests OK
- Ran: `python3 factory/bin/preflight --bogus` → usage text holds `warn base:`
- No test: .claude/skills/factory/SKILL.md → agent instructions can't be run as code. Its git commands were run as the skill states them in the scratch tests above.
- No test: README.md, CHANGELOG.md, docs/improvements/PLAN.md, docs/improvements/DEVLOG.md → prose. I read them against the code and the skill.
