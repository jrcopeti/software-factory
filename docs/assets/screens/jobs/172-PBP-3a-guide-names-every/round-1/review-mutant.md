VERDICT: CHANGES

## Summary
- Reviewed 4b4375d
- Static pass: `test_each_source_list_is_read` only checks that `model_keys()` is non-empty, and the one new case removes a `models.*` key. Nothing checks that the `<section>.model` keys are read. The `model_keys()` result is never compared with the config's contents.
- 7 mutants run, 2 survived (M1, and M2/M6 which are one gap: a dropped `models.*` key).
- A PASS would cover only the mutants listed below.

## Findings
1. [build] [SURVIVED] The `<section>.model` keys can be dropped from the reader unnoticed. Mutant: tests/test_repo_agents_doc.py:41 (`keys += [f"{name}.model" ...]` → `pass`). Input: the real config and the real guide. Wrong output it allows: `model_keys()` returns only the seven `models.*` keys, so the guide could lose `conflicts.model`, `pr_body.model`, `pr_tour.model` or `recheck.model` and the test stays green.
   Assert: a page that lacks `` `recheck.model` `` (or any one section key) is reported as `{"model keys": ["recheck.model"]}`, and `model_keys()` includes every section key.
2. [build] [SURVIVED] A `models.*` key can be dropped from the reader unnoticed. Mutant: tests/test_repo_agents_doc.py:40 and :43 (`for k in config["models"]` → all but the last key, and `sorted(keys)` → `keys[:-1]`). Input: the real guide, which names every key today. Wrong output it allows: the reader skips a key, so a future key that is in the config but not in the guide passes.
   Assert: `model_keys()` has one entry per key under `models` in the config. For example, it equals `models.<k>` for each `k` in the config, or a removed key other than `models.add-step` is reported.

## Mutants
- tests/test_repo_agents_doc.py:41: `keys += [section.model ...]` → `pass`. Tests: `python3 -m unittest tests.test_repo_agents_doc`. survived
- tests/test_repo_agents_doc.py:40: `config["models"]` keys → all but the last. Tests: same. survived
- tests/test_repo_agents_doc.py:57: `k not in named` → `k not in spans and False`. Tests: same. killed
- tests/test_repo_agents_doc.py:64: drop `+ model_keys()` from `full_page()`. Tests: same. killed
- tests/test_repo_agents_doc.py:41: drop `isinstance(value, dict)`. Tests: same. killed (errors)
- tests/test_repo_agents_doc.py:42: `sorted(keys)` → `keys[:-1]`. Tests: same. survived
- tests/test_repo_agents_doc.py:73: remove `model_keys` from the tuple in `test_each_source_list_is_read`. Tests: same. survived (a test-only line, noted under Notes)

## Judged claims
None.

## Notes
- Removing `model_keys` from the tuple in `test_each_source_list_is_read` survives. That is expected, since the tuple is the test itself. Rating 3.
- The new removal case only covers `models.add-step`. Rating 5, and covered by the findings above.

## Where I ran
- Worktree: .worktrees/172-PBP-3a-guide-names-every-mutant
- Ran: `python3 -m unittest tests.test_repo_agents_doc` on the unmutated tree → 9 tests OK
- Ran: the same command for each of the seven mutants above → 4 killed, 3 survived
- No mutant: docs/agents.md, CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md → Markdown, static pass only
