VERDICT: PASS

## Summary
- `factory/bin/preflight` gets a new `base_check(offline)`. `main` calls it on every run, with or without `--planning`. It fetches `origin/<base>` through the renamed `run_git` helper. It prints `warn base:` lines for behind, diverged, can't compare, a failed fetch and another branch, and an `ok` line when the base is level or only ahead. None of these lines can fail preflight.
- `--offline` skips the fetch and the comparison, and the branch line still prints. The docstring (which is also the usage text) covers all of this.
- The skill's `## Before you start` keeps the FAIL rule. It adds the safe `git pull --ff-only` followed by a second preflight run, the three cases that stop the run, "Never switch branches" and the `base_branch` key.
- The tests cover every case in requirement 9, plus only-ahead, a detached HEAD and a missing local base. The CHANGELOG, the plan row, the devlog and README step 4 are all updated.

## Findings
None.

## Notes
- `tests/test_preflight_brain.py` is not on the spec's Files list. Its `fetches()` filter now skips the base fetch in the test repo. Without it, the brain tests would count the new fetch, so this keeps existing tests correct and adds no new behaviour.
- The `ok` line says "up to date with origin/<base>" even when the local base is only ahead. The spec offers this wording as its example for "level or only ahead", so it is acceptable.
- Requirement 4 ("A detached HEAD counts as another branch (see Assumptions)") is met by the "a detached HEAD" wording, which the Assumptions allow.
- Prose check: `owners.prose` is `README.md`. Criterion 10 holds. Step 4 says preflight warns when the checkout is behind, has diverged or is on another branch, and that the skill pulls with `git pull --ff-only` only in the safe case and otherwise stops. `grep -n ff-only README.md` hits line 79, inside step 4. The other preflight lines in README.md (25, 143, 186) stay true after this diff.
