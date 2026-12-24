VERDICT: PASS

## Summary
- `docs/dashboard.md` has the six required `##` sections in order, plus the title and intro.
- I ran the [prose] acceptance greps on the branch. Criteria 1 to 5 hold: 5 key facts, 3 config-key lines, 29 term lines with no listed term missing. README counts are `archive` 0, guide link 1, banned phrases 0, `factory/bin/dashboard` 1.
- The README dashboard detail and the hooks paragraph are replaced by one three-line paragraph linking `docs/dashboard.md`. Nothing else in the README changed.
- The `GLOBS` entry, the changelog line, the PLAN status cell and the devlog entry are all present. The guide also includes the corrections and new facts the builder passed with `brief-add`.

## Findings
None.

## Notes
- The guide says the port comes from a hash of the main worktree path, not from `ports`. This follows the builder's documented correction against the code. It differs from the spec's brief, which said "set from `ports`". The `ports` key is not named in the guide, and no acceptance criterion requires it.
- The guide adds facts such as the 127.0.0.1-only listener and the repo name source. These came from `brief-add` (requirement 3), so they are not scope creep.
- `tests.test_repo_links` and `tests.test_config_literals` passed in `checks.md`, so criteria 3 and 6 hold.
