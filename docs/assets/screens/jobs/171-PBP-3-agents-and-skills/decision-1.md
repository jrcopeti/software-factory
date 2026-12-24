ESCALATE

## Why
The prose-writer is blocked:

`python3 -m unittest tests.test_config_literals` fails with
`docs/agents.md:126: \`factory\`: bare config-owned literal`. Line 126 is the skills table row for the
`factory` skill. Its name must stay a code span of exactly `factory` (the completeness test requires
that), and it equals the `labels.queue` default, so the scan flags it. I removed the other hit
(line 183) by rewording. The owner of `tests/config_literals.allow` (build) must add a kept-default
entry for `docs/agents.md` in the allow file's format, like the `README.md: \`factory\` | ...` line,
with the table row's text as the line prefix and a comment that the skills table names the skill.
That file is not in `prose.files`.
