# Feedback 1

From @jrcopeti after the job was needs-human.

Round 3 ended with the adversarial reviewer still asking for changes (round-3/review-adversarial.md, two REASONED findings). Code, spec, mutant and security passed. Fix both findings and keep the docs in step. Branch head when this was written: 36543b0.

1. [build] Fast-forward to exactly the ref preflight compared, not to whatever upstream the branch tracks.
   - Finding: preflight compares refs/heads/<base> with refs/remotes/origin/<base> (factory/bin/preflight:172), but the skill then runs a bare `git pull --ff-only` (.claude/skills/factory/SKILL.md:296), which follows the branch's configured upstream. With no upstream set (a repo first pushed without -u, and the test harness's repo), the pull fails every time and every session stops. With an upstream other than origin/<base>, the "safe" pull fast-forwards unrelated work into the local base, and the second preflight run then reports diverged.
   - Change: in `## Before you start`, replace the pull with `git merge --ff-only origin/<base>`, where `<base>` is named through the `base_branch` key (never its value; tests/test_config_literals.py enforces this). Preflight has already fetched origin/<base>, so no second fetch is needed. `git merge` sets ORIG_HEAD, so the `git diff --name-only ORIG_HEAD HEAD` check at SKILL.md:298 keeps working. Check that and say so in build.md.
   - Make the preflight hint match: the behind line at factory/bin/preflight:181 ("run git pull --ff-only") and the docstring at factory/bin/preflight:16 should name the same `git merge --ff-only origin/<base>`, with the real base filled in, as the line does now.
   - Tests: update the exact-string assertions (tests/test_skill_factory.py:146 and the behind-line tests in BaseBranchTest, including test_one_commit_behind_warns). Add a BaseBranchTest case in a clone whose base has no upstream (`git branch --unset-upstream <base>`) and is two commits behind: running the command the skill names fast-forwards it, and a second preflight run prints the `ok` base line. Add one where the base's upstream points at another remote branch: the command still lands exactly on origin/<base>.
   - Done when: no `git pull` is left in `## Before you start` or in the preflight behind line, the new tests fail against 36543b0 and pass on your branch, and `bash factory/checks.sh` passes.

2. [build] Widen the new-session check to every file the orchestrator session loaded at start.
   - Finding: `git diff --name-only ORIG_HEAD HEAD -- .claude` (SKILL.md:298) only looks under .claude. A fast-forward that changes only CLAUDE.md or AGENTS.md gets past it, although the session loaded both when it started, so it would carry on under stale rules. That is the mismatch this step exists to prevent.
   - Change: make the paths `.claude CLAUDE.md AGENTS.md`, and reword SKILL.md:298-299 so the reason names the skill, the agents and the project instructions this session loaded. factory/project.md needs no entry, because each agent reads it fresh when spawned. Say that in one clause so a reviewer doesn't flag it.
   - Tests: update the assertion at tests/test_skill_factory.py:154 so it requires all three paths in the command.
   - Done when: the skill's diff command lists .claude, CLAUDE.md and AGENTS.md, the skill test pins that, and checks pass.

3. [build] Keep CHANGELOG.md and docs/improvements/DEVLOG.md in step with items 1 and 2. The CHANGELOG entry and the IMP-2 DEVLOG entry currently say the skill pulls. Add a round-4 paragraph to the DEVLOG explaining why it now fast-forwards to origin/<base>. Leave the PLAN row's status as it is.

4. [prose] README.md step 4 of `## Using it` (lines 76-88) must match items 1 and 2: the factory skill runs `git merge --ff-only origin/<base>` instead of `git pull --ff-only` and runs preflight again, it stops when that fails, and after a fast-forward that changed anything under .claude, CLAUDE.md or AGENTS.md it stops and asks for a new session. Criterion 10 (`grep -n ff-only README.md` hits step 4) still holds with the new command. Name the `base_branch` key, never its value.

Context, no change asked: three behaviours stay as they are for now and will be decided at approval. The skill goes on after a fetch-failed or can't-compare line (SKILL.md:302). The .claude new-session stop is wider than requirement 8. Preflight runs once per session, so a PR merged mid-run can leave later jobs behind (already recorded as open in the DEVLOG). Don't widen scope for them, and don't add a preflight rerun per job.
