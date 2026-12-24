VERDICT: CHANGES

## Summary
- Reran all three round 1 attacks. The tag named like the base and the fetch refspec that skips the base are fixed and pass now. The skill now decides a failed pull, a second run that is still behind, and the fetch-failed and can't-compare lines.
- New attacks on `base_check` all held up: a force-pushed origin, a base with a slash in its name, a branch named `heads/main`, a repo with no `origin` remote, and a base that doesn't exist on origin.
- REASONED, caused by this change: the skill now runs `git pull --ff-only` in the middle of a session, after the factory skill's text is already loaded. Nothing tells the orchestrator to re-read `SKILL.md` after a pull that changed it. The new `factory/bin/*` scripts then run under the old orchestration rules, which is the same kind of mismatch this step exists to prevent.
- REASONED, not caused by this change: preflight runs once per session, so a PR merged during the session (by auto-merge or by the owner) leaves local base stale for the jobs that start after it.
- The spec has acceptance criteria. 108 tests in the preflight, brain, skill and config-literal suites pass, and the gate is green.

## Caused by this change
1. [build] [REASONED] After the skill pulls, it keeps following the `SKILL.md` text it loaded before the pull. Where: `.claude/skills/factory/SKILL.md:294-297` (the new `## Before you start` bullet: "run `git pull --ff-only`, then run `factory/bin/preflight` again"). Why: the orchestrator loads the factory skill's text when `/factory run` is invoked, and preflight runs only after that. Before this change, the owner pulled before starting a session, so the skill text and the scripts always came from the same commit. Now the pull happens inside the session. When the pulled commits change `.claude/skills/factory/SKILL.md` (or its `references/`, or the agent files), the on-disk `factory/bin/job` and the agents are new while the orchestrator's rules are old. The source note behind this step describes that exact mismatch: job 140 looped in build because the orchestration and the merged step 8a disagreed. The skill says nothing about re-reading itself after a pull, and nothing about telling the owner to restart the session.
   Not proved because: what an agent keeps in context can't be run as a unit test. Spec req. 8 sets the pull and the second preflight run, and doesn't decide what happens to the skill text that is already loaded.
   Check: add one rule after the pull. For example: when `git pull --ff-only` changed any file under `.claude/` (check with `git diff --name-only ORIG_HEAD HEAD -- .claude`), re-read this skill before going on, or stop and ask the owner to start a new session. Then extend `BeforeYouStartSkillTest` to cover the new sentence.

## Found, not caused by this change
1. [REASONED] Local base goes stale again during a long session. Where: `.claude/skills/factory/SKILL.md:289` ("Run `factory/bin/preflight` once per session"), which the new bullets at 292-302 inherit. Why: with `auto_merge.enabled`, or when the owner merges a PR on GitHub during a session, `origin/<base>` moves ahead and local base doesn't. Jobs started later in that session read old `factory/bin/job`, `PLAN.md` and agent files from the main checkout. That is the stale-main incident again, only later in the session. The issue summary says "the factory skill pulls before any job, so a run never uses stale scripts". The skill's "before any job starts or resumes" covers only the first preflight of the session.
   Not proved because: the once-per-session rule existed before this change, and the spec doesn't decide whether the check should repeat.
   Check: decide whether `/factory run` should run preflight again (with its pull rule) before it starts each new job, or after each merge.

## Hunted, nothing broke
- Round 1, finding 1 (a tag `main` gives `heads/main`): `symbolic-ref -q HEAD` with `refs/heads/` stripped now prints no branch line. A branch actually named `heads/main` still gets a line naming `heads/main`, which is correct.
- Round 1, finding 2 (a refspec that doesn't map the base): the explicit `+refs/heads/<base>:refs/remotes/origin/<base>` refspec moves `origin/main`, and preflight reports 2 behind.
- Round 1, finding 3 (pull failure and lines the skill didn't decide): the skill now stops when the pull fails or the second run is still behind, pulls only once, and goes on with a note to the owner on the fetch-failed and can't-compare lines. The CHANGELOG and README match.
- Force-pushed origin (a non-fast-forward): the `+` in the refspec lets the fetch succeed, and preflight prints one `diverged` line instead of a fetch failure.
- A base with a slash (`release/1`): the fetch, the comparison and the line text are all correct.
- No `origin` remote, and a base missing on origin: each prints exactly one fetch-failed `warn base:` line, and the exit code is unchanged.
- Timeout path: on POSIX, `subprocess.run` with a timeout kills the child and only waits for it, so an ssh grandchild holding the pipes can't hang preflight.
- `rev-list --left-right --count` uses fully qualified refs, so a tag can't make the comparison ambiguous. Every outcome goes through `warn()` or `check(..., True, ...)`, so nothing reaches `failed`.
- `doctor` (`bin/software-factory:448-459`) runs `preflight --offline`, prints its output and only counts the exit code. A new branch line can't make doctor fail.
- Docstring: `preflight --bogus` prints usage text containing `warn base:` and "--offline skips the base fetch and the behind check".

## Where I ran
- Worktree: .worktrees/162-IMP-2-warn-when-the-adversarial
- Ran: `python3 -m unittest tests.test_adv_base -v` on the branch (scratch file with 7 tests: the two round 1 regressions, force-pushed origin, a base with a slash, a branch named `heads/main`, no origin remote, a base missing on origin) → 7 OK
- Ran: `python3 -m unittest tests.test_preflight tests.test_preflight_brain tests.test_skill_factory tests.test_config_literals` → 108 tests OK
- Ran: `python3 factory/bin/preflight --bogus` → usage text holds `warn base:` and the `--offline` sentence
- No test: .claude/skills/factory/SKILL.md → agent instructions can't be run. Finding 1 is reasoned from the order of skill loading and the pull.
- No test: README.md, CHANGELOG.md, docs/improvements/PLAN.md, docs/improvements/DEVLOG.md → prose and status rows, checked by reading them against the code
