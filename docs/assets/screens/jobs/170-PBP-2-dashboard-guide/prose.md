STATUS: READY

# Prose: Dashboard guide: move the README's dashboard detail to docs/dashboard.md

## Summary
- Wrote `docs/dashboard.md` with the six required sections from the Docs brief and `brief-add.md`.
- Replaced the README's dashboard and hooks paragraphs with one short paragraph linking the guide.
- Left the rest of `README.md` alone.

## Changes
- `docs/dashboard.md`: new guide. Applies the brief-add corrections: the dashboard port comes from a hash of the main worktree path, not the `ports` key, so the guide names no `ports` key. The Build column holds `build`, `prose` and `gate`.
- `README.md`: lines 42 to 55 replaced by a three-line paragraph with a link to `docs/dashboard.md`. The hooks paragraph is removed, as the spec says.

## Acceptance criteria
1. [x] [prose] six `##` sections in order: `grep -n '^## '` prints the six names in order.
2. [x] [prose] key facts: the grep prints 5.
3. [x] [prose] config keys, no values: the guide names the three `dashboard.*` keys, and `tests.test_config_literals` passes.
4. [x] [prose] other facts: every listed term is present, and the count of matching lines is well above 15.
5. [x] [prose] README: `archive` count 0, link present, removed terms absent, `factory/bin/dashboard` kept.
6. [x] [prose] links: `tests.test_repo_links` passes.

## Validation
- `python3 -m unittest tests.test_config_literals tests.test_repo_links`: passed (26 tests).

## Log
### Round 1
Brief mode. Wrote the guide and the README paragraph, committed and pushed.
