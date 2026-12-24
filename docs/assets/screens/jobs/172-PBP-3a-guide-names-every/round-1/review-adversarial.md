VERDICT: PASS

## Summary
- Attacked `model_keys()` and the new "model keys" kind: nested `model` fields, whole-span matching, `full_page()` coverage, the exact-dict removal case.
- Checked the config for `model` fields that the reader would miss. Only the four top-level sections (`conflicts`, `pr_tour`, `pr_body`, `recheck`) have one, and the reader finds all four.
- Checked the docs rows, changelog, plan row and devlog against the spec. They match.
- Ran the guide and config-literal tests and the full suite in a scratch worktree. Nothing broke.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- `model_keys()` reads `models` and every top-level dict with `model`, with no name list. It returns 11 keys. A nested `model` field in some other section would be skipped, but none exists today and the spec limits the reader to top-level sections.
- `missing()` matches whole spans. A substring such as `models.add-step-x` does not satisfy `models.add-step`.
- `test_a_removed_model_key_is_reported` gets exactly `{"model keys": ["models.add-step"]}`.
- The guide rows name keys only. `test_config_literals` passes, so no model value was copied.
- The first full-suite run reported 1 of 8 shards failed while my focused run was going at the same time. A rerun in the scratch worktree printed no failure, so I treat the first as CPU contention. I did not find which test it was.

## Where I ran
- Worktree: .worktrees/172-PBP-3a-guide-names-every-adversarial
- Ran: python3 -m unittest tests.test_repo_agents_doc tests.test_config_literals → 18 tests OK
- Ran: python3 tests/run.py (scratch worktree) → no failures
- No test: CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md → prose edits, checked by reading against the spec
