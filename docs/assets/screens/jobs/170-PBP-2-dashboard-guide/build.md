STATUS: READY

# Build: Dashboard guide: move the README's dashboard detail to docs/dashboard.md

## Summary
- `CHANGELOG.md` has the step's Unreleased → Changed line, linked to issue #506.
- `docs/public-prose/PLAN.md` marks PBP-2 `done 2026-12-24 (#506)`, and `DEVLOG.md` has the PBP-2 entry.
- I checked every README dashboard fact against the code and passed 19 facts (2 corrections, 17 new) with `job brief-add`.
- `tests/test_config_literals.py` scans `docs/dashboard.md`. In round 2 a new test fails if the scan stops reading it, which answers the mutant review.
- Draft PR #515 is open. The prose-writer wrote `docs/dashboard.md` and `README.md`.

## Changes
- `tests/test_config_literals.py`: adds `"docs/dashboard.md"` to `GLOBS` and names it in the module docstring's list of scanned files. In round 2, `test_the_dashboard_guide_is_scanned` asserts that `files()`, the list the scan reads, includes `docs/dashboard.md`.
- `CHANGELOG.md`: one line at the top of `## Unreleased` → `### Changed` on the move to `docs/dashboard.md`, linking issue #506.
- `docs/public-prose/PLAN.md`: only the PBP-2 row's Status cell changed, `todo` → `done 2026-12-24 (#506)`. The PR number wasn't known when this was committed, so I followed the spec's assumption.
- `docs/public-prose/DEVLOG.md`: appended `## 2026-12-24: PBP-2, the dashboard guide` after the PBP-1 entry. In round 2 the entry gained a line on the mutant review fix.

## Acceptance criteria
7. [x] [build] `tests/test_config_literals.py` scans the guide: `grep -n '"docs/dashboard.md"' tests/test_config_literals.py` prints `52:    "docs/dashboard.md",`, inside `GLOBS`. `grep -n 'docs/dashboard.md'` also matches line 8 of the module docstring. `python3 -m unittest tests.test_config_literals` passes (8 tests, including the new `test_the_dashboard_guide_is_scanned`).
8. [x] [build] `CHANGELOG.md` has the step's line: `sed -n '/^## Unreleased/,/^## [0-9v]/p' CHANGELOG.md | grep -c 'docs/dashboard.md'` prints 1. The line links `[#506](https://github.com/jrcopeti/software-factory/issues/506)`.
9. [x] [build] The plan row is done and its other cells are untouched: `grep -n '^| PBP | 2 |' docs/public-prose/PLAN.md` ends with `| done 2026-12-24 (#506) |`. `git diff origin/main -- docs/public-prose/PLAN.md` shows 1 line changed, and the old and new lines differ only in the last cell (`| todo |` → `| done 2026-12-24 (#506) |`).
10. [x] [build] The devlog has the step's entry: `grep -n '^## .*PBP-2' docs/public-prose/DEVLOG.md` prints `89:## 2026-12-24: PBP-2, the dashboard guide`, after the PBP-1 entry at line 70. The entry lists the two corrections, says no fact was dropped, and lists the `brief-add` facts. It does not name or quote the brain.
11. [x] [build] Each fact was checked against the code. See "Facts checked" below. `job.json` `brief_add` holds 19 `docs/dashboard.md` facts, including the card links (when each link shows, new tab, no drawer on click) and the currency toggle (when the server sends the rate, and the instant redraw).

### Facts checked
- `factory/lib/board.py`: `COLUMNS` (seven columns, with the stages and who line each one holds), `FLAGS` (`MERGE IT`, `your call`, `asked author`, `rejected`, and `approved` → `MERGE IT`), the problems (unreadable `job.json`, NaN/Infinity/out-of-range numbers, duplicate id, `round` above `MAX_ROUNDS`, non-finite `cost_usd`, bad tokens), the tone rules, `brain_line`, `tour` (any stage, needs the file for the job's PR), `pr_status`, and the repo name. All README facts hold.
- `factory/dashboard/board.js`: the link row order and when each link shows, the PR status chip and its tones, the token figure (`870`, `12.3k`, `1.2M`) and its tooltip with four counts, the meta line (risk, cost, tokens, run time, `ended` date in the archive), the brain line, the archive and unarchive buttons and their names, the owner hint, the top bar totals (`<n> running` / `<n> archived`, `API-equivalent`, `<n> tokens`), and the currency `money()`. All README facts hold.
- `factory/dashboard/drawer.js`: the `DD/MM/YYYY HH:MM:SS` stamp, the header (id, stage, round, cost, run time, then started and ended), the file groups and tones, opening with Enter or Space and closing with Escape, and links and buttons opening no drawer. All README facts hold.
- `factory/dashboard/main.js`: the two-second poll, `installed.json` version (blank when unusable), the currency toggle (euro by default, stored, hidden with no rate, names `Switch to dollars` / `Switch to euro`), the archive request status line and error text. All README facts hold.
- `factory/dashboard/theme.js` and `dashboard.html`: the system theme read once on load, stored choice, blocked storage, the toggle names, the footer's three `/factory` commands, and the Board / Archive switch. All README facts hold.
- `factory/bin/job` usage and `factory/lib/commands.py` / `store.py`: `archive <job>...`, `--all`, `--older-than`, `--auto` (count line only, missing or 0 does nothing), `unarchive` sets kept, archiving by hand clears kept, an unfinished job refuses the run, already-archived skip line, count line, events logged in `events.jsonl`. All README facts hold.
- `factory/lib/dashboard_server.py` and `factory/bin/dashboard`: background `gh` refresh every `dashboard.pr_state_cache_seconds`, `eur_per_usd` read on each `board.json`, and the port.

Dropped facts: none.

Corrections passed: (1) the Build column also holds `gate`. (2) The dashboard's port is not set from `ports`. It comes from a hash of the main worktree's path (stable per project, the same for a job worktree, and a taken port moves to the next). The spec's brief said "set from `ports`".

## Validation
- `python3 -m unittest tests.test_config_literals tests.test_repo_links`: passed (round 2, at a6c8542).
- Mutant check: with `"docs/dashboard.md",` removed from `GLOBS`, `python3 -m unittest tests.test_config_literals` fails on `test_the_dashboard_guide_is_scanned`, so the mutant is now killed. I restored the line afterwards.
- The grep commands for criteria 7 to 10 above: as expected.
- `git status --porcelain`: empty. The branch is pushed (a6c8542) and draft PR #515 is open.

## Log
### Round 1
- Read the spec, the README dashboard paragraphs (lines 42 to 55) and the dashboard and archive code. I checked each fact against the code.
- Passed 19 facts to the prose-writer with `job brief-add` for `docs/dashboard.md`: two corrections (the Build column holds `gate`, and the port does not come from `ports`) and 17 new facts. I did not touch `README.md` or `docs/dashboard.md`.
- Commits: `test(config): scan docs/dashboard.md for copied config values`, `docs(changelog): note the dashboard guide move`, `docs(public-prose): mark PBP-2 done in the plan and devlog`.
- Proposals, out of scope here: `AGENTS.md` names `core.hooksPath` but not the `gitleaks` and `exiftool` installs (noted in the PR body and devlog). Once the PR is known, the plan row could read `(#515)` in place of `(#506)`.

### Round 2
- review-mutant finding 1 ([SURVIVED]: removing `docs/dashboard.md` from `GLOBS` broke no test). Fixed with a killing test, `test_the_dashboard_guide_is_scanned`, which asserts the guide is among the files the scan reads. The test fails on the mutant and passes on the branch. Commit `test(config): check that the scan reads the dashboard guide`.
- DEVLOG: added one line to the PBP-2 entry on this fix, because the review changed what was built. Commit `docs(public-prose): note the mutant review fix in the devlog`.
- review-code, review-spec and review-adversarial: all PASS with no findings. Their notes agree with the port correction (the guide does not name `ports`), so I changed nothing for them.
- I re-checked criteria 7 to 11 on a6c8542.
