STATUS: READY

# Prose: Warn when the checkout is behind the base

## Summary
- Reworded README step 4 of `## Using it` to cover the base-branch warning and the skill's fast-forward.
- Added the brief-add facts: warnings never fail preflight, `--offline` keeps the branch warning, the fetch uses an explicit refspec, and the skill stops only on some warnings.
- Left the rest of the README alone.

## Changes
- `README.md` step 4: preflight fetches the base branch (`base_branch`) and warns when behind, diverged or on another branch. The skill runs `git pull --ff-only` only when on the base branch with no tracked changes and only behind, and otherwise stops and shows the warning. No stale claims found elsewhere in the README.

- Round 5: README step 4 now names the full ref, `git merge --ff-only refs/remotes/origin/<base>`, as the skill and preflight's behind line do (brief-add round 5). Also rewrapped the short broken line near the end of step 4; no wording change.

- Round 4: README step 4 now says the skill runs `git merge --ff-only origin/<base>` without fetching again (it was `git pull --ff-only`), stops when the merge fails, and stops for a new session after a fast-forward that changed `.claude`, `CLAUDE.md` or `AGENTS.md` (SKILL.md lines 291-303). `base_branch` is named as a key only.

- Round 3: README step 4 now says that after a pull that changed anything under `.claude` the skill stops and asks for a new session, because the session loaded the old skill and agents (SKILL.md lines 298-299).

- Round 2: README step 4 no longer says the skill stops on every other warning. It lists the stop cases (diverged, another branch, tracked changes, failed pull, still behind on the second run), says it goes on with the checkout on a fetch-failed or can't-compare line, and names the explicit refspec fetch.

## Acceptance criteria
10. [x] [prose] README step 4 of `## Using it` says preflight warns when the checkout is behind the base, diverged or on another branch, and that the factory skill fast-forwards with `git merge --ff-only refs/remotes/origin/<base>` only in the safe case and otherwise stops: README.md step 4 says this, and `grep -n "ff-only" README.md` prints a line in step 4.

## Validation
- `python3 -m unittest tests.test_config_literals`: passed (7 tests).

## Log
### Round 1
Brief mode. Wrote step 4 from the Docs brief and brief-add.md, with no config value copied.

### Round 2
Brief mode. Applied the two round 2 brief-add facts to step 4; checked against SKILL.md lines 294-302. `grep -n ff-only README.md` still hits step 4.

### Round 3
Brief mode. Applied the round 3 brief-add fact to step 4 and committed it. No `[prose]` findings in the round 2 reviews. Criterion 10 re-checked: `grep -n ff-only README.md` hits step 4.

### Round 4
Fix-up from feedback item 4, brief mode. Rewrote step 4's fast-forward sentences and committed. Criterion 10 re-checked: `grep -n ff-only README.md` hits step 4 (line 81). `tests.test_config_literals` passes.

### Round 5
Brief mode. Named the full ref in step 4 and rewrapped one short line. Criterion 10 re-checked: `grep -n ff-only README.md` hits step 4 (line 81). `tests.test_config_literals` passes.
