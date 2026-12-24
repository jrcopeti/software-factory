# Guide names every model key

> Issue #519: PBP-3a-Guide names every model key

## Summary
- Epic step PBP-3a of `docs/public-prose/PLAN.md`. Intake accepted it as written, with low risk.
- `docs/agents.md` names every model key in `factory/config.json` except `models.plan-epic` and `models.add-step`. The prose-writer adds both to the skills table.
- `tests/test_repo_agents_doc.py` gets a fifth source reader, `model_keys()`, read from the config with no list of names, and a `"model keys"` kind in `missing()`.
- The builder also writes the changelog line, marks the plan row done and adds a devlog entry.

## Context
- `docs/agents.md` is the agents and skills guide. Each stage line already names its model key as a code span (`models.intake`, `models.spec-writer`, `models.builder`, `models.prose-writer`, `models.approver`, `pr_body.model`, `pr_tour.model`, `recheck.model`, `conflicts.model`). The `## Skills` table has rows for `plan-epic` and `add-step` with the columns Skill, Who runs it and When. Neither row names a model key. The file matches `prose_paths`, so only the prose-writer edits it.
- `factory/config.json` (protected, read only) holds `models` with seven keys: `intake`, `spec-writer`, `builder`, `approver`, `plan-epic`, `add-step` and `prose-writer`. Four top-level sections have a `model` field: `conflicts`, `pr_tour`, `pr_body` and `recheck`. `routing` and `surface_reviewers` map reviewers to models but have no `model` field.
- `tests/test_repo_agents_doc.py` has four source readers (`agents()`, `skills()`, `subcommands()`, `job_files()`). `missing(page)` collects the page's code spans with `SPAN` and returns the names each kind misses, matched against whole spans. `full_page()` builds a page with one `- \`name\`` line per entry. `test_each_source_list_is_read` checks that each reader returns something. The `test_a_removed_*_is_reported` cases remove one span from `full_page()` and assert the exact dict `missing()` returns. The new reader and case follow the same pattern. The file has the `test_repo_` prefix, which ADR 12 (`docs/adr/0012-tests-are-grouped-by-what-they-run.md`) gives to tests that read repo files.
- `tests/test_config_literals.py` already scans `docs/agents.md` and fails when a doc copies a config value. The guide names keys only, never values such as the model name.
- `CHANGELOG.md` `## Unreleased` / `### Changed` already has the PBP-3 line about `docs/agents.md` and its test, linking `#507`.
- `docs/public-prose/PLAN.md` row `| PBP | 3a |` has status `todo`. The PBP-3 row shows the done format, `done 2026-12-24 (#507)`. `docs/public-prose/DEVLOG.md` ends with the entry `2026-12-24: PBP-3a added, the guide names every model key`. The plan's Docs to update rows for 3a name `docs/agents.md`, `tests/test_repo_agents_doc.py` and `CHANGELOG.md`.

## Requirements
1. In the `## Skills` table of `docs/agents.md`, the `plan-epic` row names `models.plan-epic` and the `add-step` row names `models.add-step`, each as a code span saying the key sets the skill's model. Neither row names the model value. No other wording in the guide changes. The prose-writer does this from the Docs brief.
2. `tests/test_repo_agents_doc.py` gets a reader, `model_keys()`, that loads `factory/config.json` (path from `ROOT`) and returns, sorted, `models.<key>` for every key under `models` plus `<section>.model` for every top-level section whose value is a dict with a `model` field. Every name comes from the config. The function holds no list or literal of key or section names other than the strings `"models"` and `"model"`.
3. `missing()` gets a `"model keys"` kind that lists each `model_keys()` entry not equal to a whole code span on the page, the same way `agents`, `skills` and `job files` match.
4. `full_page()` also emits one span per `model_keys()` entry, so `test_a_page_with_every_name_misses_nothing` still passes.
5. `model_keys` joins the tuple in `test_each_source_list_is_read`.
6. A new case, `test_a_removed_model_key_is_reported`, removes the `` `models.add-step` `` span from `full_page()` and asserts `missing()` returns exactly `{"model keys": ["models.add-step"]}`.
7. The module docstring of `tests/test_repo_agents_doc.py` also names model keys.
8. `CHANGELOG.md` gets one line under `## Unreleased` / `### Changed`: the agents guide names every model key, and its test fails when the guide leaves one out. Link `[#519](https://github.com/jrcopeti/software-factory/issues/519)`, like the PBP-3 line does for its issue.
9. In `docs/public-prose/PLAN.md`, the `| PBP | 3a |` row's status cell changes from `todo` to `done <date> (#519)`, where `<date>` is the build date (YYYY-MM-DD). Nothing else in the row changes.
10. `docs/public-prose/DEVLOG.md` gets a new dated entry at the end, `## <date>: PBP-3a, the guide names every model key`. It records what was built: the two rows, the `model_keys()` reader and its kind, the new case, and anything the reviews found. Earlier entries stay as they are.
11. `factory/config.json` and every other protected path stay unchanged.

## Files
- docs/agents.md
- tests/test_repo_agents_doc.py
- CHANGELOG.md
- docs/public-prose/PLAN.md
- docs/public-prose/DEVLOG.md

## Docs brief
### docs/agents.md
- Section `## Skills`, the table. In the `plan-epic` row, say that the skill runs on the model set by `models.plan-epic`. In the `add-step` row, say that it runs on the model set by `models.add-step`. Use the same wording as the stage lines ("on the model set by `models.<key>`"). Each key is a code span with the exact text `models.plan-epic` or `models.add-step`.
- Name the keys only, never the model value. `tests/test_config_literals.py` fails on a copied value.
- Keep the rows' existing facts (who runs it, that `plan-epic` uses `sync-issues.py` and `add-step` uses `next-number.py`). Change nothing else in the guide.

## Acceptance criteria
1. [prose] The `plan-epic` row of the skills table in `docs/agents.md` holds the code span `models.plan-epic`, and the `add-step` row holds `models.add-step`. Verify: `grep -n '^| `plan-epic`.*`models.plan-epic`' docs/agents.md` and `grep -n '^| `add-step`.*`models.add-step`' docs/agents.md` each print one line.
2. [prose] `docs/agents.md` names no model value from the config, and its config-literal scan passes. Verify: `python3 -m unittest tests.test_config_literals` passes.
3. [build] The guide test passes against the real guide, including the new kind. Verify: `python3 -m unittest tests.test_repo_agents_doc` passes, with `test_the_page_misses_nothing` among the tests run.
4. [build] Removing the `models.add-step` span from `full_page()` reports exactly that key. Verify: `python3 -m unittest tests.test_repo_agents_doc.AgentsDocTest.test_a_removed_model_key_is_reported` passes and asserts `{"model keys": ["models.add-step"]}`.
5. [build] `model_keys()` returns all seven `models.*` keys and `conflicts.model`, `pr_tour.model`, `pr_body.model` and `recheck.model`, read from the config. Verify: `python3 -c 'import sys; sys.path.insert(0, "tests"); import test_repo_agents_doc as t; print(t.model_keys())'` prints those eleven names.
6. [build] The reader holds no list of key names. Verify: read `model_keys()` in `tests/test_repo_agents_doc.py`. Its only string literals are `"models"` and `"model"` (plus any path parts), and it names no key such as `intake` or `pr_tour`.
7. [build] `CHANGELOG.md` has one new Unreleased line linking issue #519. Verify: `grep -c 'issues/519' CHANGELOG.md` prints 1, and the line sits under `## Unreleased`.
8. [build] The plan row is done and the devlog has the entry. Verify: `grep '^| PBP | 3a |' docs/public-prose/PLAN.md` ends with `| done <date> (#519) |`, and `grep -n 'PBP-3a, the guide names every model key' docs/public-prose/DEVLOG.md` prints the new heading after the existing "PBP-3a added" entry.
9. [build] No protected path changed. Verify: `git diff --name-only origin/main...HEAD` lists none of `protected_paths` in `factory/config.json`.

## Out of scope
- Reading or checking `routing` or `surface_reviewers` reviewer models (intake left these out).
- Any other wording change in `docs/agents.md`, including other tables and stage lines.
- Editing `factory/config.json` or any protected path.
- A general config-key checker for other docs, or a shared helper module for the readers.
- Changing the other four kinds or the `SPAN` pattern.
- An `### Upgrading` changelog note: there is no config edit.

## Assumptions
- The reader is called `model_keys()` and the new case `test_a_removed_model_key_is_reported`, after the existing names. Reason: the issue names no function and the pattern is clear.
- "A section with a `model` field" means a top-level config value that is a dict with a `model` key. Reason: that gives exactly the four sections intake lists.
- The changelog line goes under `### Changed`, beside the PBP-3 line, and links the issue, not a PR. Reason: the PBP-3 line does the same, and the PR number isn't known at build time.
- The plan status uses the issue number, `done <date> (#519)`, like the PBP-3 row's `(#507)`. Reason: same epic, same convention.
- The devlog entry is new and dated at the end. The existing "PBP-3a added" entry stays as it is. Reason: the devlog is append-only.
