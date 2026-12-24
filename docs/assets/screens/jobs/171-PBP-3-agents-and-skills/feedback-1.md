# Feedback 1

From @jrcopeti after the job was needs-human.

1. [build] Allow the skills-table cell `factory` in docs/agents.md.

Finding: `python3 -m unittest tests.test_config_literals` fails with "docs/agents.md:126: `factory`: bare config-owned literal". Line 126 is the skills-table row for the `factory` skill: | `factory` | The owner, with `/factory run`, ... |. The cell names the skill and has to stay a code span of exactly `factory`, because tests/test_repo_agents_doc.py requires every folder in .claude/skills/ as a whole code span. It isn't a copy of labels.queue. It only happens to match that default.

Fix: add one kept-default entry to tests/config_literals.allow in the file's existing format (see the README.md: `factory` | You label a GitHub issue line). Use a prefix taken from that table row that is specific enough to match only this cell, e.g.:
docs/agents.md: `factory` | The owner, with `/factory run`  # the skills table names the factory skill, not the queue label
Do not reword docs/agents.md and do not weaken the scan or the completeness test.

Test: `python3 -m unittest tests.test_config_literals tests.test_repo_agents_doc tests.test_repo_links` all pass, then `bash factory/checks.sh` is green.

Done when: the entry is committed on the job branch and pushed, the three suites above pass, and build.md is READY with this item in its log. Prose criterion 2 then holds as written.
