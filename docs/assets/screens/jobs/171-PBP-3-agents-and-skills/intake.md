DECISION: ACCEPT
RISK: low
SURFACES: none
RESCOPED: no
TYPE: docs

## Summary
- Accepted as written: PBP-3 of the public-prose epic, a new reference guide at `docs/agents.md`.
- The guide covers the stages and their agents, the skills, the job-folder files, every job command and how the tests are laid out.
- A new repo test keeps the guide complete. It fails when an agent, a skill, a `job` subcommand or a job-folder file is missing from the page.
- Low risk. It adds one doc, one test, one `GLOBS` entry and one changelog line, and changes no runtime code.

## Scope
Build exactly what step 3 of `docs/public-prose/PLAN.md` lists:

- **`docs/agents.md`, stages:** one section per stage in pipeline order: intake, spec, build, prose, gate, review, approve, the PR extras (PR body, tour, recheck), merge and sync-base. Each section says:
  - which agent runs the stage. Name its file in `.claude/agents/` where one exists. PR body and tour run from skills, not from agent files, so say that instead of inventing an agent file.
  - which config key sets the model (`models.<agent>`, `routing`, `surface_reviewers`, `conflicts.model`, `pr_tour.model`, `pr_body.model`, `recheck.model`). Never give the value.
  - what the stage reads, which file it writes and that file's first line (`VERDICT`, `GATE`, `STATUS`, `DECISION`).

  The review section has one paragraph per reviewer: code, spec, adversarial, mutant, ux, ui and security. Each paragraph says when that reviewer runs, by risk or by surface. Sync-base also covers the conflict-resolver.
- **Skills:** a table of `factory`, `plan-epic`, `add-step` and `pr-body`, with who runs each and when. Add the outside skills the agents call: humanizer, pr-tour and the two grilling skills.
- **Job folder:** one line for each entry in the Files section of `.claude/skills/factory/SKILL.md` under `factory/jobs/<job-id>/`, plus the worktree.
- **Commands:** one line for each subcommand in the usage text of `factory/bin/job`, including `archive` and `unarchive`. Then one line each for `gate`, `preflight`, `dashboard`, `sync-issues.py` and `next-number.py`. Each line says what the command does and who runs it: the owner, the orchestrator or an agent.
- **Tests:** how to run them (`bash factory/checks.sh`, `tests/run.py`, `FACTORY_TEST_JOBS`, the fake `gh`, `agent-browser` for the browser test), and where a new test goes by the file prefixes of ADR 12.
- **Test:** a new `tests/test_repo_agents_doc.py` reads its lists from the sources, not from a copied list: the files in `.claude/agents/`, the folders in `.claude/skills/`, the subcommands in the `job` usage text and the job-folder files in that Files section. It fails when any of them is not named in `docs/agents.md`. Also add `docs/agents.md` to `GLOBS` in `tests/test_config_literals.py`.
- **Changelog:** one Unreleased line in `CHANGELOG.md`.

Left out: any change to `README.md`. PBP-5 adds the links to this guide and moves the preflight fast-forward detail here. Also left out: any change to the agents, skills or scripts the guide describes. Where the guide finds the code doing something the docs don't say, it describes what the code does.

## Why
The step is fully specified by its plan row, and the plan's Decisions bind its voice. `docs/agents.md` doesn't exist yet and is already in `prose_paths` in `factory/config.json`, so the prose-writer will write it. The sources the new test reads all exist and can be parsed: 14 agent files in `.claude/agents/`, four skill folders, the usage block at the top of `factory/bin/job` and the Files block in `.claude/skills/factory/SKILL.md`. The work is one new doc plus one test that follows the pattern of the `test_repo_*` files, so it is low risk and fits in one PR. PBP-1 and PBP-2 have merged, so the order the plan asks for holds.

## Questions
