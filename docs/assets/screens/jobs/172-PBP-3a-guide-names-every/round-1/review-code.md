VERDICT: PASS

## Summary
- The guide's `plan-epic` and `add-step` rows now name `models.plan-epic` and `models.add-step`, with no model value.
- `model_keys()` reads `factory/config.json` and holds no key list. `missing()` gains a "model keys" kind, and `full_page()` includes the keys.
- A new test removes `models.add-step` from a full page and expects exactly that key reported.
- CHANGELOG, DEVLOG and PLAN status are updated. Commits are one-line Conventional Commits. Checks already passed.

## Findings
None.

## Judgement calls
None.

## Notes
- `model_keys()` treats any top-level dict with a `model` field as a section, so a future non-agent section with that field would also need a guide entry. This is what the spec asks for.
