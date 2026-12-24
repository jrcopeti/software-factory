VERDICT: PASS

## Summary
- Round 2 added `test_each_model_key_in_the_config_is_reported_when_removed` (the mutant fix). I attacked it and the reader again.
- The new test is green and checks all 11 keys one at a time, each as the exact dict `{"model keys": [key]}`.
- The section names hard-coded in that test (`conflicts`, `pr_tour`, `pr_body`, `recheck`) match the config today. The reader `model_keys()` still holds no name list, as the spec requires.
- Guide rows, changelog, plan row: unchanged since round 1 and still match the spec.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- The reader's sections: the config has `model` in exactly `conflicts`, `pr_tour`, `pr_body`, `recheck`. All four are covered by the new test.
- A new section with a `model` field would be found by the reader. The new test would not list it, but the page test would then fail against `docs/agents.md`, so a miss is still caught.
- Whole-span matching, the exact-dict removal case and the config-literals scan all hold.

## Where I ran
- Worktree: .worktrees/172-PBP-3a-guide-names-every-adversarial
- Ran: python3 -m unittest tests.test_repo_agents_doc tests.test_config_literals → 19 tests OK
- Ran: python3 listing config sections with a `model` field → conflicts, pr_tour, pr_body, recheck
- No test: CHANGELOG.md, docs/public-prose/PLAN.md, docs/public-prose/DEVLOG.md, docs/agents.md → prose, checked by reading against the spec; the gate ran the full suite (1455 OK)
