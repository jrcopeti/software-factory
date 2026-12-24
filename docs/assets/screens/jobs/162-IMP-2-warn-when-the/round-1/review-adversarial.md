VERDICT: CHANGES

## Summary
- Attacked `base_check` in `factory/bin/preflight` (branch detection, fetch, rev-list comparison, offline path), the new `## Before you start` skill rules, the brain-test `fetches()` filter and the README/CHANGELOG claims.
- PROVED: when the repo has a tag (or another ref) named like the base, `symbolic-ref --short` returns `heads/main`, so preflight warns "the checkout is on heads/main, not main" while the checkout is on main. Under the new skill rule, that false line stops every factory run.
- REASONED: when the fetch refspec doesn't map the base (for example a `--single-branch` clone of another branch), `git fetch origin <base>` leaves `origin/<base>` stale, and preflight prints `ok ... up to date` while the base is behind.
- REASONED: the skill doesn't say what to do when `git pull --ff-only` fails (proved here: a base with no upstream, which is how the test harness sets up its repo), when the second preflight still warns, or on a `fetch failed` / `can't compare` line. The CHANGELOG says "anything else stops the run", but the skill doesn't say so.
- Spec has acceptance criteria. All 10 builder tests and the existing suites pass.

## Caused by this change
1. [build] [PROVED] A ref named like the base makes preflight say the checkout is on another branch. Where: `factory/bin/preflight` `base_check`, `run_git(REPO, "symbolic-ref", "-q", "--short", "HEAD")`. `--short` gives the shortest *unambiguous* name, so a tag `main` (or a remote `main` with a HEAD ref) turns `refs/heads/main` into `heads/main`, which is `!= base`.
   Test (scratch `tests/test_adv_base.py`):
   ```python
   import sys
   from tests.harness import Env

   class AdvBaseTest(Env):
       def preflight(self, *args):
           return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", *args])

       def warns(self, res):
           return [x for x in res.stdout.splitlines() if x.startswith("warn base:")]

       def test_a_tag_named_like_the_base_is_not_another_branch(self):
           # spec req 4: the branch line prints only when the current branch is not <base>
           self.git("tag", "main")
           res = self.preflight("--offline")
           self.assertEqual([x for x in self.warns(res) if "checkout is on" in x], [], res.stdout)
   ```
   Command: `python3 -m unittest tests.test_adv_base`
   Input: checkout on `main`, plus a tag named `main`. Expected (req. 4 and AC 3: the line prints only when the current branch is not `<base>`): no branch line. Actual: `warn base: the checkout is on heads/main, not main`. Passes on `origin/main`, where the line doesn't exist.
   Damage: the skill's new rule stops on any branch line and never switches branches, so a repo with a release tag named like its base (`main`, `develop`) can't start any job until the owner deletes the tag. Fix: use `symbolic-ref -q HEAD` and strip `refs/heads/`.
2. [build] [REASONED] A fetch that doesn't update `origin/<base>` reports "up to date" against a stale ref. Where: `factory/bin/preflight` `base_check`, `run_git(REPO, "fetch", "origin", base)` followed by `rev-list ... refs/heads/<base>...refs/remotes/origin/<base>`. Why: `git fetch origin main` updates `refs/remotes/origin/main` only when a configured `remote.origin.fetch` refspec maps it. In a `--single-branch` clone of another branch, or with a narrowed refspec, the fetch succeeds and only writes FETCH_HEAD. The comparison then runs against the old ref and prints `ok   base: local main is up to date with origin/main` while the base is 2 commits behind. That is the stale-main incident this step exists to catch, now reported as fine. Ran in scratch: `git config remote.origin.fetch +refs/heads/dev:refs/remotes/origin/dev`, pushed 2 commits from a second clone, and preflight printed only that `ok` line.
   Not proved because: req. 3 says to compare with `refs/remotes/origin/<base>`, and the code does exactly that. No criterion decides the unmapped-refspec case, so the expected "behind" is my own reading of the step's goal.
   Check: decide whether to fetch with an explicit refspec (`git fetch origin +refs/heads/<base>:refs/remotes/origin/<base>`) or compare against FETCH_HEAD, so that the `ok` line is never printed from a ref the fetch didn't move.
3. [build] [REASONED] The skill leaves several new `warn base:` outcomes undecided, which can lead to a loop or an unguarded start. Where: `.claude/skills/factory/SKILL.md` lines 292-299 (`## Before you start`). Why: (a) `git pull --ff-only` fails when the base has no upstream. Proved in scratch on the harness repo, which pushes `main` without `-u`: pull exits 1 with "There is no tracking information for the current branch". It also fails when an untracked file would be overwritten, which `--untracked-files=no` doesn't check. The skill says to run preflight again but not what to do when the pull fails or the second run still prints the behind line, so an agent either pulls again in a loop or carries on with a stale base. (b) The skill names no action for the `git fetch origin <base> failed/timed out` line or the `can't compare` line. The CHANGELOG entry says "Anything else stops the run", but the skill lists only three stopping cases, so an agent reading the skill goes ahead.
   Not proved because: skill behaviour can't be run as a unit test. Spec req. 8 fixes `git pull --ff-only` and the three stopping cases, and decides neither the pull-failure case nor these two lines.
   Check: add one rule to the skill, for example: if the pull fails or the second preflight still prints any `warn base:` line other than an accepted one, stop and show the owner. Also say whether a fetch-failed or can't-compare line stops the run or lets it go ahead, and make the CHANGELOG match.

## Found, not caused by this change
None.

## Hunted, nothing broke
- `--offline` detection (`"--offline" in argv`). The flag set is validated first, and offline skips both the fetch and the comparison while the branch line still prints. Survived.
- Fetch failure with multi-line stderr: it is joined into one line, so there is exactly one `warn base:` line. A timeout is caught, and subprocess.run kills the child. Survived.
- `rev-list --left-right --count` order (left = local = ahead, right = origin = behind) and the diverged, only-ahead and level branches. All checked against the builder's tests, and the counts are right.
- Fully qualified refs (`refs/heads/`, `refs/remotes/origin/`) in the comparison, so a tag named `main` doesn't confuse rev-list, only `--short`.
- Missing local base: rev-list fails, one `can't compare` warning, no crash, exit code unchanged.
- Never fails: every path goes through `warn()` or `check(..., True, ...)`, nothing is appended to `failed`, and no exception escapes except a missing `base_branch` key. Other required keys are indexed the same way, so that is not new.
- `run_git` rename: every `brain_git` call site was updated, and the brain suite passes.
- `fetches()` filter in `tests/test_preflight_brain.py`: the brain at `tmp/mybrain` never contains the `tmp/repo` path, so brain fetches are still counted.
- README and CHANGELOG claims match the code, except the CHANGELOG's "anything else stops the run" (finding 3).

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-adversarial (removed after the run)
- Ran: `python3 -m unittest tests.test_adv_base` on the branch → 3 failures: the tag test (finding 1), the refspec test (finding 2, `ok ... up to date` while 2 behind), and the pull test (finding 3a, pull exits 1 with no tracking information)
- Ran: same file on `origin/main` → the tag test passes (no base line exists there); the other two fail because the feature is absent
- Ran: `python3 -m unittest tests.test_preflight tests.test_preflight_brain tests.test_skill_factory` on the branch → 97 tests OK
- No test: README.md, CHANGELOG.md, docs/improvements/PLAN.md, docs/improvements/DEVLOG.md → prose and status rows; read against the code
- No test: .claude/skills/factory/SKILL.md → agent instructions can't be executed; covered by finding 3's reasoning and the pull run
