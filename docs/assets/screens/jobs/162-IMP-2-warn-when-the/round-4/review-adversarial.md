VERDICT: CHANGES

## Summary
- The spec has acceptance criteria. Owner feedback 1 adds a contract for round 4: "Fast-forward to exactly the ref preflight compared". The builder's test `test_the_named_command_lands_on_origin_base_whatever_the_upstream` says the same thing.
- I reran round 3's attacks against the new `git merge --ff-only origin/<base>` sequence. All of them now pass. A base with no upstream fast-forwards and the second run is `ok`. An upstream of `origin/dev` doesn't bring dev's work in, and main lands on `refs/remotes/origin/main`. A fast-forward that changes only `CLAUDE.md` and `AGENTS.md` is now listed by the skill's new-session diff, even after the second preflight run.
- New and PROVED, caused by this change: the short name `origin/<base>` in the skill command and in the behind line is ambiguous when a local branch (or tag) called `origin/main` exists. Git then resolves it to that branch, not to `refs/remotes/origin/main`, which is the ref preflight compared. The merge can do nothing, or it can fast-forward unmerged local work into main.
- 17 BaseBranchTest tests, plus the skill, config-literal and brain suites, pass. `preflight --bogus` still shows `warn base:`, the merge command and the `--offline` sentence.

## Caused by this change
1. [build] [PROVED] The command that "lands on origin/<base>" goes somewhere else when a ref named `origin/<base>` exists outside `refs/remotes/`. Where: `factory/bin/preflight` `base_check`, the behind line `run git merge --ff-only origin/{base}`. Also `.claude/skills/factory/SKILL.md` `## Before you start` ("run `git merge --ff-only origin/<base>`") and the docstring line. Preflight compares the full refs `refs/heads/{base}...refs/remotes/origin/{base}`. The command uses the short name `origin/main`, and git looks that name up as `refs/tags/origin/main` first, then `refs/heads/origin/main`, then `refs/remotes/origin/main`. A local branch called `origin/main` is a common slip (`git checkout -b origin/main`), and when one exists it wins. Git only prints "warning: refname 'origin/main' is ambiguous." and exits 0.
   Test (scratch `tests/test_adv_base.py`; it subclasses the branch's `BaseBranchTest`, so `push_from_other`, `warns` and `base_lines` come from there):
   ```python
   import unittest
   from tests.test_preflight import BaseBranchTest as _B


   class AdvBase(_B):
       def skill_merge(self):
           """The skill's safe-case sequence: run the merge the skill names, base filled in."""
           return self.run_cmd(["git", "merge", "--ff-only", "origin/main"], cwd=self.repo)

       def rev(self, ref):
           return self.run_cmd(["git", "rev-parse", ref], cwd=self.repo).stdout.strip()

       def test_local_branch_named_origin_main_hijacks_the_merge(self):
           self.run_cmd(["git", "branch", "origin/main"], cwd=self.repo)  # stale copy, a common slip
           self.push_from_other(2)
           first = self.warns(self.preflight())
           self.assertEqual(len(first), 1, first)
           self.assertIn("2 commits behind", first[0])
           res = self.skill_merge()
           print("\nMERGE rc", res.returncode, "OUT", res.stdout.strip(), "ERR", res.stderr.strip())
           print("SECOND", self.base_lines(self.preflight()))
           self.assertEqual(self.rev("main"), self.rev("refs/remotes/origin/main"),
                            "the merge did not land on the ref preflight compared")

       def test_local_branch_named_origin_main_with_work_is_merged_in(self):
           self.run_cmd(["git", "switch", "-q", "-c", "origin/main"], cwd=self.repo)
           self.commit(self.repo, {"stray.txt": "wip\n"}, "stray")
           self.run_cmd(["git", "switch", "-q", "main"], cwd=self.repo)
           self.push_from_other(1)
           first = self.warns(self.preflight())
           self.assertEqual(len(first), 1, first)
           res = self.skill_merge()
           print("\nMERGE rc", res.returncode, "ERR", res.stderr.strip())
           print("SECOND", self.base_lines(self.preflight()), "stray:", (self.repo / "stray.txt").exists())
           self.assertFalse((self.repo / "stray.txt").exists(), "unmerged local work was fast-forwarded into main")
   ```
   Command: `python3 -m unittest tests.test_adv_base -v`.
   Input (a): a local branch `origin/main` at the old main, and origin 2 ahead. Expected: the merge lands main on `refs/remotes/origin/main` (owner feedback 1, item 1). Actual: exit 0, "Already up to date.", the ambiguity warning on stderr, main unchanged. The second run still prints `2 commits behind ... run git merge --ff-only origin/main`. The skill stops, and the line tells the owner to run the same command, which does nothing.
   Input (b): a local branch `origin/main` with one unmerged commit (`stray.txt`), and origin 1 ahead. Expected: main lands on `refs/remotes/origin/main`, without `stray.txt`. Actual: exit 0, and main fast-forwards to the stray branch. `stray.txt` is now in the main checkout, and the second run prints `diverged: 1 commits ahead and 1 behind`.
   Both tests fail on ee6f490. On `origin/main` they can't run at all, because there is no `BaseBranchTest` and no behind line before this change, and the merge command is new in round 4.
   Damage: in case (b), the "safe" fast-forward puts unmerged work into the local base. The main checkout's `factory/bin/*` and `.claude/*` then come from that work until the owner resets by hand, and that is the stale-or-wrong-code mismatch this step exists to prevent. A tag named `origin/<base>` beats the remote ref in the same way.
   Fix hint: name the full ref in the skill, the behind line and the docstring: `git merge --ff-only refs/remotes/origin/<base>`, with `<base>` still named through the `base_branch` key. Update the exact-string assertions in `BaseBranchTest` and `BeforeYouStartSkillTest`, and add one of the tests above. `run_the_named_command` will then cover it automatically. Criterion 10's `grep ff-only README.md` still matches, and the README step 4 sentence goes to the prose-writer.

## Found, not caused by this change
1. [REASONED] The local base goes stale again later in a long session (carried over from rounds 2 and 3, and recorded as open in the DEVLOG). Where: `.claude/skills/factory/SKILL.md` "Run `factory/bin/preflight` once per session". Why: a PR merged during the session moves `origin/<base>`. Not proved because: the rule existed before this change, and owner feedback 1 keeps it on purpose. Check: decide at approval, as the feedback says.

## Hunted, nothing broke
- Round 3 finding 1 is fixed. With no upstream (`--unset-upstream`), the skill's merge fast-forwards and the second run prints the `ok` line. With main tracking `origin/dev`, which holds unmerged work, the merge lands exactly on `refs/remotes/origin/main` and `unmerged.txt` stays out.
- Round 3 finding 2 is fixed. A fast-forward that changes only `AGENTS.md` and `CLAUDE.md` makes `git diff --name-only ORIG_HEAD HEAD -- .claude CLAUDE.md AGENTS.md` list both, also after the second preflight run, because `git merge` sets ORIG_HEAD and preflight leaves it alone.
- Round 2 regressions are covered by the branch's own tests, and all pass: a tag named `main`, a refspec that skips the base, a force-pushed origin, a missing local base, an unfetchable origin, `--offline`, `--planning` and another branch.
- The skill no longer contains `git pull`, and the docstring and behind line name the same command with the real base filled in.

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-adversarial
- Ran: `python3 -m unittest tests.test_adv_base -v` at ee6f490 (5 scratch tests, plus the 17 inherited BaseBranchTest tests) → 37 OK, 2 FAIL (`test_local_branch_named_origin_main_hijacks_the_merge`, `test_local_branch_named_origin_main_with_work_is_merged_in`)
- Ran: the same 2 tests with `origin/main`'s `factory/bin/preflight` and `tests/test_preflight.py` → import error: no BaseBranchTest and no behind line before this change
- Ran: `python3 -m unittest tests.test_skill_factory tests.test_config_literals tests.test_preflight_brain` → 61 tests OK
- Ran: `python3 factory/bin/preflight --bogus` → the usage text holds `warn base:`, the merge command and the `--offline` sentence
- No test: .claude/skills/factory/SKILL.md → agent instructions can't run as code. I ran its git commands, as written, in the scratch tests above.
- No test: README.md, CHANGELOG.md, docs/improvements/DEVLOG.md, docs/improvements/PLAN.md → prose. I read them against the code and the skill.
