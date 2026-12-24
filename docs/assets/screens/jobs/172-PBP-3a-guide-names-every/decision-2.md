APPROVE

## Summary
- Epic step PBP-3a: the agents guide now names `models.plan-epic` and `models.add-step`, and its test fails when the guide leaves out any model key in the config.
- Round 1's mutant review found two gaps: the reader could drop a `models.*` key or every `<section>.model` key and the tests stayed green. Round 2 added a case that removes each key one at a time, and both gaps are now caught.
- Round 2 gate is `GATE: PASS` (1455 tests), and all four reviews are `VERDICT: PASS`.
- Five files changed, all docs or tests. No file matches `escalate_paths` or `protected_paths`.

## Why
Every acceptance criterion is met, and I reran the guide test and the config-literal test myself (19 tests OK). The change stays inside intake's Scope. As the epic step requires, it marks the PBP 3a row done in `docs/public-prose/PLAN.md` and adds a `docs/public-prose/DEVLOG.md` entry. It doesn't touch money, access, the pipeline, secrets, dependencies or any product decision.

## Acceptance criteria
1. `plan-epic` and `add-step` rows name `models.plan-epic` and `models.add-step`: met. The diff of `docs/agents.md` shows both code spans and no other change in the guide.
2. No model value in the guide, config-literal scan passes: met. I ran `tests.test_config_literals` and it passed.
3. Guide test passes against the real guide: met. I ran `tests.test_repo_agents_doc` and it passed, including `test_the_page_misses_nothing`.
4. Removing `models.add-step` reports exactly that key: met. `test_a_removed_model_key_is_reported` asserts `{"model keys": ["models.add-step"]}` and passes.
5. `model_keys()` returns all eleven names: met. build.md shows the printed list, and the code reads them from the config.
6. The reader holds no list of key names: met. I read `model_keys()`. Its only literals are the path parts plus `"models"` and `"model"`. The four section names appear only in the round-2 test, which the spec reviewer accepted because the no-literal rule covers only the reader.
7. One Unreleased changelog line linking #519: met. It's under `## Unreleased` / `### Changed`.
8. Plan row done and devlog entry added: met. The row reads `done 2026-12-24 (#519)`, and the new dated entry comes after the existing "PBP-3a added" entry.
9. No protected path changed: met. `git diff --name-status` lists only `CHANGELOG.md`, `docs/agents.md`, `docs/public-prose/DEVLOG.md`, `docs/public-prose/PLAN.md` and `tests/test_repo_agents_doc.py`.
