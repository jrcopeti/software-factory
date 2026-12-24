VERDICT: PASS

## Summary
- `docs/agents.md` skills table now names `models.plan-epic` and `models.add-step`, no model value, nothing else changed.
- `model_keys()` reads the config with no key list, and `missing()`, `full_page()` and the tuple are wired as asked.
- `test_a_removed_model_key_is_reported` asserts exactly `{"model keys": ["models.add-step"]}`.
- CHANGELOG line, PLAN row (`done 2026-12-24 (#519)`) and DEVLOG entry are present. No protected path changed.
- `tests.test_repo_agents_doc` and `tests.test_config_literals` pass (18 tests).

## Findings
None.

## Notes
- Prose criteria 1 and 2 hold: both rows carry the exact code spans, and the config-literal scan passes.
- The reader's only name literals are `"models"` and `"model"`.
