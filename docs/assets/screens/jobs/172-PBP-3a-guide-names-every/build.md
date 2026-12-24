STATUS: READY

# Build: Guide names every model key

## Summary
- `tests/test_repo_agents_doc.py` has a fifth reader, `model_keys()`. It reads every model key from `factory/config.json` and holds no list of names. `missing()` has a "model keys" kind for it.
- The guide now names all eleven keys. The prose stage added `models.plan-epic` and `models.add-step`, so `test_the_page_misses_nothing` passes.
- Round 2 fixes both mutant findings with a new case. It removes each config model key from a full page in turn and expects exactly that key reported.
- CHANGELOG line (#519), PLAN row `done 2026-12-24 (#519)`, and a DEVLOG entry, which now also records the mutant fix. Draft PR #520.

## Changes
- `tests/test_repo_agents_doc.py`:
  - Round 1: added `model_keys()` and the `"model keys"` kind. `full_page()` now includes the keys, `test_each_source_list_is_read` reads them, and `test_a_removed_model_key_is_reported` was added. The module docstring now names model keys.
  - Round 2: added `test_each_model_key_in_the_config_is_reported_when_removed`. It loops over `models.<k>` for each key under `models` in the config, plus the four section keys written as literals (`conflicts.model`, `pr_tour.model`, `pr_body.model`, `recheck.model`). For each key it asserts that removing the span reports `{"model keys": [key]}`.
- `CHANGELOG.md`: one line under `## Unreleased` / `### Changed`, linking issue #519.
- `docs/public-prose/PLAN.md`: the PBP 3a status cell is now `done 2026-12-24 (#519)`.
- `docs/public-prose/DEVLOG.md`: new entry `## 2026-12-24: PBP-3a, the guide names every model key`. Round 2 added a bullet on the mutant review fix.

## Acceptance criteria
3. [x] [build] The guide test passes against the real guide, including the new kind: `python3 -m unittest tests.test_repo_agents_doc` ran 10 tests, all OK, `test_the_page_misses_nothing` among them. The tree includes the prose commit 4b4375d.
4. [x] [build] Removing `models.add-step` from `full_page()` reports exactly that key: `python3 -m unittest tests.test_repo_agents_doc.AgentsDocTest.test_a_removed_model_key_is_reported` printed OK. The test asserts `{"model keys": ["models.add-step"]}`.
5. [x] [build] `model_keys()` returns the eleven names: the `python3 -c ... print(t.model_keys())` command printed `['conflicts.model', 'models.add-step', 'models.approver', 'models.builder', 'models.intake', 'models.plan-epic', 'models.prose-writer', 'models.spec-writer', 'pr_body.model', 'pr_tour.model', 'recheck.model']`.
6. [x] [build] The reader holds no list of key names: `model_keys()`'s only literals are the path parts `"factory"` and `"config.json"`, plus `"models"` and `"model"`. The section names appear only in the new test, not in the reader.
7. [x] [build] One new Unreleased line linking #519: `grep -c 'issues/519' CHANGELOG.md` printed 1. The line is the first bullet under `### Changed` in `## Unreleased`.
8. [x] [build] The plan row is done and the devlog has the entry: `grep '^| PBP | 3a |' docs/public-prose/PLAN.md` ends with `| done 2026-12-24 (#519) |`. `grep -n 'PBP-3a, the guide names every model key' docs/public-prose/DEVLOG.md` printed line 143, after the "PBP-3a added" entry at line 129.
9. [x] [build] No protected path changed: `git diff --name-only origin/main...HEAD` lists only `CHANGELOG.md`, `docs/agents.md`, `docs/public-prose/DEVLOG.md`, `docs/public-prose/PLAN.md` and `tests/test_repo_agents_doc.py`.

## Validation
- `python3 -m unittest tests.test_repo_agents_doc`: 10 tests, OK.
- `python3 -m unittest tests.test_config_literals`: OK.
- I applied the reviewed mutants by hand to a copy of the file and ran the test file against each, then restored the file:
  - Section keys dropped (`keys += ...` → `pass`): failed, 4 failures. Killed.
  - `sorted(keys)` → `sorted(keys)[:-1]`: failed. Killed.
  - `config["models"]` → all but the last key: failed. Killed.
- Pre-commit hook: passed on every commit. `git status --porcelain` is clean, and the branch is pushed.

## Log
### Round 1
- Added `model_keys()`, the "model keys" kind, the `full_page()` entries and the removal case to `tests/test_repo_agents_doc.py`. Also added the changelog line, the PLAN status and the DEVLOG entry.
- Passed three facts on `docs/agents.md` to the prose-writer through `job brief-add`.
- Pushed the branch and opened draft PR #520.

### Round 2
- review-mutant finding 1 ([SURVIVED], `<section>.model` keys could be dropped): fixed with `test_each_model_key_in_the_config_is_reported_when_removed`. It asserts that removing each section key (`recheck.model` and the others) reports `{"model keys": [key]}`. The mutant now fails.
- review-mutant finding 2 ([SURVIVED], a `models.*` key could be dropped): fixed by the same case, which covers every key under `models` in the config. Both mutants (all but the last key, and `[:-1]`) now fail.
- Added a line about the fix to the PBP-3a DEVLOG entry, since the review changed what was built.
- The code, spec and adversarial reviews passed, so there was nothing to change for them.
