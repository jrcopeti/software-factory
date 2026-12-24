STATUS: READY

# Build: Agents and skills guide

## Summary
- `tests/test_repo_agents_doc.py` reads the agent files, skill folders, `job` subcommands and job-folder entries from the sources and reports what `docs/agents.md` misses.
- `tests/test_config_literals.py` scans `docs/agents.md`, and has a test that checks it does.
- `tests/config_literals.allow` has a kept-default entry for the `factory` cell in the skills table of `docs/agents.md` (round 2).
- Round 3 adds two cases to the completeness test: a page without a skill, and a page without a job-folder file, each reports the name that's missing. These kill the two mutants that survived.
- The changelog line is in, row PBP 3 in the epic's plan is done, and the devlog has an entry. Draft PR #517 is open.

## Changes
- `tests/test_repo_agents_doc.py` (new, round 1): it builds the four lists from the sources. `missing(page)` returns the names that no code span holds as its whole text. Round 3 adds `test_a_removed_skill_is_reported` (drops `factory`) and `test_a_removed_job_file_is_reported` (drops `spec.md`).
- `tests/test_config_literals.py` (round 1): `"docs/agents.md"` is in `GLOBS` and the docstring, and `test_the_agents_guide_is_scanned` checks it.
- `tests/config_literals.allow` (round 2): new line ``docs/agents.md: `factory` | The owner, with `/factory run`  # the skills table names the factory skill, not the queue label``.
- `CHANGELOG.md` (round 1): one `### Changed` line that links #507.
- `docs/public-prose/PLAN.md` (round 1): the PBP 3 Status cell is now `done 2026-12-24 (#507)`.
- `docs/public-prose/DEVLOG.md` (round 1): new entry `## 2026-12-24: PBP-3, the agents and skills guide`. Round 3 adds one bullet on the mutant review fix.

## Acceptance criteria
5. [x] [build] `tests/test_repo_agents_doc.py` reads its four lists from `.claude/agents/`, `.claude/skills/`, the usage docstring of `factory/bin/job` and the `## Files` block of `.claude/skills/factory/SKILL.md`, with no hard-coded list of names: unchanged since round 1, when an empty `.claude/agents/zz-test.md` in a scratch copy made the test fail and name it. `python3 -m unittest tests.test_repo_agents_doc` now runs 8 tests and all pass, `test_the_page_misses_nothing` included, against the prose-writer's `docs/agents.md`.
6. [x] [build] The test's own cases show that removing one agent's span and removing every `job archive` span each report the missing name: `test_a_removed_agent_is_reported` and `test_removed_job_archive_spans_report_archive` pass, as do the new skill and job-file cases.
7. [x] [build] `tests/test_config_literals.py` has `"docs/agents.md"` in `GLOBS`, in its docstring and in a test on `files()`: `grep -n` finds it on lines 8, 53 and 209. `python3 -m unittest tests.test_config_literals tests.test_repo_agents_doc tests.test_repo_links`: 36 tests, OK. The line-126 `factory` hit is gone now that the allow entry is in.
8. [x] [build] `CHANGELOG.md` has one new line under `## Unreleased` → `### Changed` about `docs/agents.md` that links #507: `git diff origin/main -- CHANGELOG.md` shows the 3-line bullet.
9. [x] [build] Row PBP 3 has Status `done 2026-12-24 (#507)` with its other cells unchanged, and `DEVLOG.md` ends with a dated PBP-3 entry: in the PLAN.md diff, only the last cell changes (`todo` became `done 2026-12-24 (#507)`). The last `## ` heading in DEVLOG.md is `## 2026-12-24: PBP-3, the agents and skills guide`.
10. [x] [build] No file outside the `## Files` list changes, and `README.md` is untouched: `git diff --name-only origin/main` prints `CHANGELOG.md`, `docs/agents.md`, `docs/public-prose/DEVLOG.md`, `docs/public-prose/PLAN.md`, `tests/config_literals.allow`, `tests/test_config_literals.py` and `tests/test_repo_agents_doc.py`. `git diff --quiet origin/main -- README.md` exits 0.

## Validation
- `python3 -m unittest tests.test_config_literals tests.test_repo_agents_doc tests.test_repo_links`: 36 tests, OK.
- I applied each surviving mutant by hand (`if s not in named and False`, then `if f not in named and False`) and ran `python3 -m unittest tests.test_repo_agents_doc`. Each run failed on its new case. I restored the file after each run.
- The pre-commit hook (gitleaks) passed on the round 3 commits. The pushes to `origin/docs/issue-507-pbp-3-agents-and-skills` went through, and the tree is clean.
- I didn't run the full `bash factory/checks.sh`: the gate runs it.

## Log
### Round 1
- Wrote the completeness test, the `GLOBS` entry and its test, the changelog line, the plan status and the devlog entry. Pushed and opened draft PR #517.
- The commits use the `docs` type to match the branch, as `factory/conventions.md` requires. I reworded the two test commits before the first push.
- Passed three facts for `docs/agents.md` with `job brief-add`.
- `tests/config_literals.allow` is unchanged. It can only need an entry once the guide exists.

### Round 2
- Feedback 1, item 1 [build]: `tests.test_config_literals` failed with "docs/agents.md:126: `factory`: bare config-owned literal". I added the kept-default entry from the feedback to `tests/config_literals.allow`, in the file's existing format. `docs/agents.md`, the scan and the completeness test are unchanged. The three named suites pass (34 tests). Committed as 7084f25 and pushed.
- The DEVLOG is unchanged: no review changed what was built.

### Round 3
- The gate passed on 7084f25. The code, spec and adversarial reviews passed.
- Mutant finding 1 [SURVIVED] (the skills check could be switched off): added `test_a_removed_skill_is_reported`. A full page without `` `factory` `` must report `{"skills": ["factory"]}`. It fails when I apply the mutant. Commit 297f2de.
- Mutant finding 2 [SURVIVED] (the job-file check could be switched off): added `test_a_removed_job_file_is_reported`. A full page without `` `spec.md` `` must report `{"job files": ["spec.md"]}`. It fails when I apply the mutant. Commit 297f2de.
- Mutant notes (the padded-span `.strip()`, a loose file in `.claude/skills/`, the allow entry): optional, so I left them. Neither the sources nor the page has a case where they'd matter.
- Added one bullet to the PBP-3 devlog entry, because the review added tests. Commit 6db624d.
