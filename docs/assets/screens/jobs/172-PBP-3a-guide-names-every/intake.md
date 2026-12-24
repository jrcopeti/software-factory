DECISION: ACCEPT
RISK: low
SURFACES: none
RESCOPED: no
TYPE: docs

## Summary
- Epic step PBP-3a from `docs/public-prose/PLAN.md`: a small docs and test change.
- `docs/agents.md` already names every model key except `models.plan-epic` and `models.add-step`.
- The guide's test checks agents, skills, subcommands and job files today, but not model keys.
- Accepted as written: two skills-table rows get their key, the test gets a fourth kind, and the changelog gets one line.

## Scope
- **Guide:** in the skills table of `docs/agents.md`, the `plan-epic` row names `models.plan-epic` and the `add-step` row names `models.add-step`, each as a code span. Name the key, never its value.
- **Test:** `tests/test_repo_agents_doc.py` gets a reader that loads `factory/config.json` and returns `models.<key>` for every key under `models`, plus `<section>.model` for every top-level section that has a `model` field (today `conflicts`, `pr_tour`, `pr_body` and `recheck`). Every key name comes from the config, and the reader holds no list of names. `missing()` gets a `"model keys"` kind that matches whole code spans, the same way the other kinds do. `full_page()` names every model key, so `test_a_page_with_every_name_misses_nothing` still passes. A new case removes the `models.add-step` span from `full_page()` and expects exactly `{"model keys": ["models.add-step"]}`. The reader joins the non-empty check in `test_each_source_list_is_read`.
- **Changelog:** one Unreleased line in `CHANGELOG.md`.
- **Left out:** the `routing` and `surface_reviewers` tables. They map reviewers to models, but the step only covers `models.*` and `<section>.model`. No other wording in the guide changes.

## Why
The plan's step 3a sets this scope, and it is small. In `factory/config.json`, `models` holds seven keys, and four sections have a `model` field. `docs/agents.md` names all of them except `models.plan-epic` and `models.add-step`. The new kind follows the same pattern as the four that `missing()` in `tests/test_repo_agents_doc.py` already has. Nothing here touches merging, the trust boundary, secrets or `concurrency`.

## Questions
