STATUS: READY

# Build: Warn when the checkout is behind the base

## Summary
- `factory/bin/preflight` fetches `origin/<base>` (from `base_branch`) and prints `warn base:` lines when the local base is behind, has diverged or can't be compared, when the fetch fails, and when the checkout is on another branch. These lines never fail preflight.
- `--offline` skips the fetch and the comparison. The branch line still prints.
- The skill and the behind line name `git merge --ff-only refs/remotes/origin/<base>` (round 4 replaced the bare `git pull --ff-only`). So the fast-forward lands on exactly the ref preflight compared, whatever upstream the branch tracks.
- The new-session check diffs `.claude CLAUDE.md AGENTS.md`.
- Round 5: the command names the full ref, so a local branch or tag called `origin/<base>` can't stand in for it. A test with `base_branch` set to `trunk` checks that the line fills in the configured base.

## Changes
- `factory/bin/preflight`: `base_check(offline)` prints the branch line, fetches with `+refs/heads/<base>:refs/remotes/origin/<base>`, and compares with `rev-list --left-right --count`. The behind line ends `run git merge --ff-only refs/remotes/origin/<base>` with the real base filled in (full ref since round 5), and the docstring names the same command and says why it is the full ref.
- `.claude/skills/factory/SKILL.md` `## Before you start`: `git merge --ff-only refs/remotes/origin/<base>`, with `<base>` named through the `base_branch` key, no second fetch, and one sentence on why it is the full ref. "Merge only once." The new-session check is `git diff --name-only ORIG_HEAD HEAD -- .claude CLAUDE.md AGENTS.md`, and it says `factory/project.md` needs no check because each agent reads it fresh when spawned. No `git pull` is left in the section.
- `tests/test_preflight.py`: `BaseBranchTest`, now 19 tests. The four exact behind-line assertions name the full-ref merge. Round 4 added `test_the_named_command_fast_forwards_a_base_with_no_upstream` and `test_the_named_command_lands_on_origin_base_whatever_the_upstream`. Round 5 added `test_the_named_command_skips_a_local_branch_named_origin_base` and `test_the_named_command_names_the_configured_base` (`base_branch` is `trunk`). All four run the command that the behind line names.
- `tests/test_skill_factory.py`: `BeforeYouStartSkillTest` pins the merge command, the failed-merge stop, the three-path diff, and that the section has no `git pull`.
- `tests/test_preflight_brain.py`: `fetches()` leaves out the base fetch (from round 1).
- `CHANGELOG.md`: the `## Unreleased` `### Added` entry (#488) now says it merges to `refs/remotes/origin/<base>` and names `.claude/`, `CLAUDE.md` and `AGENTS.md`.
- `docs/improvements/DEVLOG.md`: the IMP-2 entry names the full-ref merge, and the round 4 and round 5 paragraphs explain why. `docs/improvements/PLAN.md`: IMP 2 stays `done 2026-12-23 (#488)`. Round 4 didn't touch it.

## Acceptance criteria
1. [x] [build] Behind by two prints one `warn base:` line with `2 commits behind origin/` and the fast-forward command, and the exit code is unchanged: `python3 -m unittest tests.test_preflight -k Base` passes 19 tests, including `test_behind_warns_once_and_keeps_the_exit_code`. Per owner feedback 1, the command in the line is now `git merge --ff-only refs/remotes/origin/main`, not the spec's `git pull --ff-only`.
2. [x] [build] `--offline` prints no behind line and leaves `origin/<base>` alone: `test_offline_neither_fetches_nor_compares` passes.
3. [x] [build] Another branch is named with and without `--planning` and with `--offline`: `test_another_branch_is_named_with_every_flag` passes.
4. [x] [build] A diverged base prints `diverged` and both counts, and a level base prints `ok`: `test_diverged_names_both_counts`, `test_one_ahead_and_one_behind_is_diverged`, `test_a_force_pushed_origin_is_diverged_not_a_failed_fetch` and `test_level_prints_ok_and_no_warning` pass.
5. [x] [build] An unfetchable origin prints one `warn base:` line saying the checkout is used as it is, and the exit code is unchanged: `test_an_unfetchable_origin_warns_once_and_keeps_the_exit_code` passes.
6. [x] [build] Docstring: `python3 factory/bin/preflight --bogus` prints usage text containing `warn base:` and "--offline skips the base fetch and the behind check" (checked in round 5).
7. [x] [build] Skill section: `python3 -m unittest tests.test_skill_factory tests.test_config_literals` passes (24 tests, round 5). Per owner feedback 1, the section names `git merge --ff-only refs/remotes/origin/<base>` where the spec said `git pull --ff-only`, and it has the status condition, the second preflight run, the three stop cases, "Never switch branches" and the `base_branch` key.
8. [x] [build] CHANGELOG: `grep -n "warn base" CHANGELOG.md` prints line 81, under `## Unreleased`.
9. [x] [build] Plan and devlog: `grep -n "| IMP | 2 |" docs/improvements/PLAN.md` shows `done 2026-12-23 (#488)`, and `grep -n "IMP-2" docs/improvements/DEVLOG.md` shows the entry heading at line 90.

## Validation
- `python3 -m unittest tests.test_preflight tests.test_preflight_brain tests.test_skill_factory tests.test_config_literals`: 113 tests, all pass (round 5).
- With ee6f490's `factory/bin/preflight` swapped in, both round 5 tests fail. With the mutant that hard-codes `refs/remotes/origin/main` in the behind line, `test_the_named_command_names_the_configured_base` fails. The branch file was then restored.
- Round 4: with 36543b0's preflight swapped in, the two round 4 tests failed. `git merge --ff-only` sets ORIG_HEAD, so the new-session diff works. This was checked in a scratch clone.
- `grep -rn "ff-only origin/" factory/bin/preflight .claude/skills/factory/SKILL.md CHANGELOG.md tests/` prints nothing, and the skill has no `git pull`.
- The pre-commit hook (gitleaks) passed on every commit. The full `checks.sh` is left to the gate.

## Log
### Round 1
- Built the preflight base check, the skill rules, the tests, the CHANGELOG entry and the plan/devlog update. Opened draft PR #488.
- Git's fetch error runs over several lines, so the warning joins them into one. The brain tests' fetch count picked up the new base fetch, so `fetches()` now leaves it out.
- Passed one README.md fact to the prose-writer.
- Started a full `tests/run.py` run by mistake and stopped it at once.

### Round 2
- Adversarial 1 [PROVED], a tag named `main` gives `heads/main`: fixed. The code now uses `symbolic-ref -q HEAD` and strips `refs/heads/`, and `test_a_tag_named_like_the_base_is_not_another_branch` covers it.
- Adversarial 2 [REASONED], a fetch refspec that doesn't map the base leaves `origin/<base>` stale: fixed with the explicit refspec `+refs/heads/<base>:refs/remotes/origin/<base>`. `test_behind_is_found_when_the_fetch_refspec_skips_the_base` covers it.
- Adversarial 3 [REASONED], the skill left some outcomes open: the skill now stops when the pull fails or the second run is still behind, and pulls only once. On a fetch-failed or can't-compare line it goes on with the checkout as it is and tells the owner. The CHANGELOG matches. The skill test checks both sentences. README step 4's "Otherwise it stops" is now too broad, and the refspec is a new fact, so both went to the prose-writer through `job brief-add`. README itself was not touched.
- Mutant 1 [SURVIVED], 1 behind was reported as up to date: killed by `test_one_commit_behind_warns`, plus `test_one_ahead_and_one_behind_is_diverged` for the smallest diverged case.
- Code-review notes (optional): joined the split warn literal and restored two blank lines before `ObjectFormatTest`. "1 commits" stays as written, because the plan fixes the "commits behind" wording. The `fetches()` path filter stays as it is.
- Mutant notes (optional): no timeout test was added. It would need a remote that hangs, and the brain timeout path has none either.
- Added a round 2 paragraph to the IMP-2 DEVLOG entry, because the reviews changed what was built.

### Round 3
- Mutant 1 [SURVIVED], dropping the `+` from the refspec made a force-pushed origin look like a failed fetch: killed by `test_a_force_pushed_origin_is_diverged_not_a_failed_fetch`. It asserts the single diverged line, 1 ahead and 1 behind, and that no fetch-failed line prints.
- Adversarial 1 [REASONED], after the pull the orchestrator keeps the old skill text: the skill now runs `git diff --name-only ORIG_HEAD HEAD -- .claude` after the pull. If it prints anything, the run stops and asks the owner for a new session, because agent files are loaded when the session starts too. `BeforeYouStartSkillTest` checks the sentence. The CHANGELOG and DEVLOG were updated, and the README fact went through `job brief-add`.
- Adversarial "not caused by this change" (the base goes stale later in a long session): not changed. The spec keeps preflight to once per session. Noted as left open in the DEVLOG.
- Mutant notes (timeout test, the credentials prompt, the `fetches()` filter) and the code, spec and security notes: no change, for the reasons given in round 2.

### Round 4
- Owner feedback 1, item 1 [build]: the skill now runs `git merge --ff-only origin/<base>`, and the preflight behind line and docstring name the same command. The exact-string tests were updated, and two tests were added (no upstream, and an upstream on another remote branch). Both fail against 36543b0 and pass now. `git merge` sets ORIG_HEAD, which was checked in a scratch repo.
- Item 2 [build]: the new-session diff covers `.claude CLAUDE.md AGENTS.md`. The reason names the skill, the agents and the project instructions, with one clause on why `factory/project.md` is left out. The skill test pins all three paths.
- Item 3 [build]: the CHANGELOG entry and the IMP-2 DEVLOG entry say merge, and a round 4 DEVLOG paragraph says why. The PLAN row is unchanged.
- Item 4 [prose]: README step 4 was not touched. The facts went to the prose-writer through `job brief-add`.
- Context items (going on after a fetch-failed line, the width of the new-session stop, preflight once per session): not changed, as the feedback asked.
- Commits 7313301, 18318aa, 9c91fed, pushed to the job branch.
- Fix pass 1: the gate on ee6f490 (the prose-writer's README commit on top of 9c91fed) failed one test, `tests.test_dashboard_browser_archive` `test_a_button_click_opens_no_drawer_and_a_title_click_does_in_both_views`, because `agent-browser open` timed out after 30000ms waiting for Chrome to start. Judged flaky: since 36543b0 the branch changes no dashboard file or browser test, and the failure happened while Chrome was launching, before the page loaded. `python3 -m unittest tests.test_dashboard_browser_archive` then passed all 17 tests in the worktree. READY with no new commit (this round's one flaky retry), so the gate re-runs ee6f490.

### Round 5
- Adversarial 1 [PROVED], a local branch or tag named `origin/<base>` beat the short name in the merge: fixed. The skill, the behind line and the docstring now name `refs/remotes/origin/<base>`. `test_the_named_command_skips_a_local_branch_named_origin_base` covers the adversarial's case (b): a stray branch `origin/main` with one unmerged commit. Main lands on `refs/remotes/origin/main`, and `stray.txt` stays out. Case (a), the no-op, is covered by the same assert.
- Adversarial "not caused" (stale base later in a session): not changed. Owner feedback 1 keeps it for approval.
- Mutant 1 [SURVIVED], a hard-coded `main` in the behind line: killed by `test_the_named_command_names_the_configured_base`. With `base_branch` set to `trunk` and local trunk 2 behind, the test asserts the exact line naming `refs/remotes/origin/trunk`, runs that command, and asserts that the second run prints the `ok` trunk line.
- Mutant notes (timeout, credentials prompt, `fetches()` filter, exact skill wording): no change, for the reasons in earlier rounds. `run_the_named_command` still splits the line on `"; run "`. That is deliberate: it runs exactly what the line tells the owner.
- README step 4 fact (full ref) went to the prose-writer through `job brief-add`.
- Commits 903a259, ed239a1, 581331d, pushed.
