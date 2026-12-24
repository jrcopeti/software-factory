VERDICT: PASS

## Summary
- I ran the spec's acceptance checks as shell commands on the branch: section order, key-fact greps, README loss and keep greps, the GLOBS entry, and the PLAN row diff.
- I looked for dropped facts: every term in AC4 is present in `docs/dashboard.md`, and the README has 0 matches for the removed text.
- I checked the config-values rule: no port number or config value in the guide, and `tests.test_config_literals` and `tests.test_repo_links` pass.
- I checked scope: the diff touches only the six listed files, and PLAN changes only the PBP-2 Status cell.
- Nothing broke.

## Caused by this change
None.

## Found, not caused by this change
None.

## Hunted, nothing broke
- AC1 to AC5: the six `##` headings are in order. The 5-term grep gives 5, the key grep gives 3, the 15-term grep gives 29 and none of the terms is missing. README `archive` count is 0, it has 0 removed-text matches, and it links `docs/dashboard.md`.
- AC7 to AC10: the GLOBS entry and the docstring entry are present. The CHANGELOG line links #506. The PLAN diff is one cell, `done 2026-12-24 (#506)`. The DEVLOG entry follows PBP-1 and lists the corrections and `brief-add` facts.
- Port claim: the guide says the port comes from a hash of the main worktree path. `factory/bin/dashboard` docstring lines 18 to 19 agree, so the brief's "set from `ports`" was correctly corrected. The guide does not name the `ports` key, which requirement 4 listed, and that is justified by the correction.
- Prose lines over 100 characters: the only hit is a byte-count artefact of the `…` character on a line under 100 characters.
- README: the new paragraph is 3 lines, and the hooks paragraph and the `core.hooksPath` text are gone as the spec says. Nothing else in README changed.

## Where I ran
- Worktree: .worktrees/170-PBP-2-dashboard-guide (read-only inspection of the builder's tree, no scratch worktree needed since no code was changed or tested beyond running existing tests)
- Ran: grep and awk acceptance checks from spec.md AC1 to AC5 → all match the spec's expected values
- Ran: `python3 -m unittest tests.test_repo_links tests.test_config_literals` → 26 tests OK
- Ran: `git diff origin/main -- README.md tests CHANGELOG.md docs/public-prose` → only the intended changes
- No test: docs/dashboard.md facts against the dashboard JS and server code → only spot-checked the port fact. The prose-writer's wording was not independently verified against the code.
