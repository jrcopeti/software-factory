STATUS: READY

# Prose: Guide names every model key

## Summary
- Reworded two rows of the Skills table in `docs/agents.md` (brief mode).
- Left the rest of the guide alone.

## Changes
- `docs/agents.md`, Skills table: the `plan-epic` row now ends "and runs on the model set by `models.plan-epic`", and the `add-step` row ends "and runs on the model set by `models.add-step`". This is the stage-line wording. No model value is named. No stale claims found.

## Acceptance criteria
1. [x] [prose] plan-epic row holds `models.plan-epic`, add-step row holds `models.add-step`: both lines (127, 128) match the table rows; `grep` for each span finds them.
2. [x] [prose] The guide names no model value and the config-literal scan passes: `python3 -m unittest tests.test_config_literals` passed.

## Validation
- `python3 -m unittest tests.test_config_literals tests.test_repo_agents_doc`: 18 tests, OK.

## Log
### Round 1
Brief mode. Edited the two table rows, committed, and pushed to the job branch.
