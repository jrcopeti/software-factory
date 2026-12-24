STATUS: BLOCKED

# Prose: Agents and skills guide

## Summary
- Wrote `docs/agents.md` from the Docs brief, `brief-add.md` and the code: ten stage sections, the skills table, the job folder, the commands and the tests.
- Where the code differs from the brief, the page follows the code: the approver's first line is `APPROVE` or `ESCALATE` (no `DECISION:` prefix), and `job merge` can exit with `SMALL-CONFLICT`.
- `tests.test_repo_agents_doc` and `tests.test_repo_links` pass. `tests.test_config_literals` has one failure that only a build file can fix.

## Changes
- `docs/agents.md` (new): the whole guide. Names no model value and no brain note.

## Blocked
`python3 -m unittest tests.test_config_literals` fails with
`docs/agents.md:126: \`factory\`: bare config-owned literal`. Line 126 is the skills table row for the
`factory` skill. Its name must stay a code span of exactly `factory` (the completeness test requires
that), and it equals the `labels.queue` default, so the scan flags it. I removed the other hit
(line 183) by rewording. The owner of `tests/config_literals.allow` (build) must add a kept-default
entry for `docs/agents.md` in the allow file's format, like the `README.md: \`factory\` | ...` line,
with the table row's text as the line prefix and a comment that the skills table names the skill.
That file is not in `prose.files`.

## Acceptance criteria
1. [x] [prose] Stage sections in order, then skills, job folder, commands, tests: `grep -n '^##' docs/agents.md` shows Intake, Spec, Build, Prose, Gate, Review, Approve, PR extras, Merge, Sync-base, Skills, The job folder, Commands, The tests.
2. [ ] [prose] Seven reviewer paragraphs and the model keys are present, and no model value, but `tests.test_config_literals` fails until the allow entry above exists.
3. [x] [prose] `python3 -m unittest tests.test_repo_agents_doc` passes (6 tests).
4. [x] [prose] `python3 -m unittest tests.test_repo_links` passes, including the ADR 12 link.

## Validation
- `python3 -m unittest tests.test_repo_agents_doc`: passed.
- `python3 -m unittest tests.test_repo_links`: passed.
- `python3 -m unittest tests.test_config_literals`: 1 failure, the allow entry above.

## Log
### Round 1
Brief mode. Wrote `docs/agents.md`, committed and pushed it, and stopped on the allow-file entry.
