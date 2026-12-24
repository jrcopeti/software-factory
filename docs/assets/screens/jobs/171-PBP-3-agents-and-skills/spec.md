# Agents and skills guide

> Issue #507: PBP-3-Agents and skills guide

## Summary
- PBP-3 of the public-prose epic: a new reference guide, `docs/agents.md`, covering the stages and their agents, the skills, the job-folder files, every command and the test layout.
- The prose-writer writes the guide from the Docs brief below. The builder writes the completeness test, the `GLOBS` entry, the changelog line and the epic's plan row and devlog entry.
- The new `tests/test_repo_agents_doc.py` reads its lists from the sources (`.claude/agents/`, `.claude/skills/`, the `job` usage text, the factory skill's Files block). It never keeps a copied list, so a new agent or command fails it until the guide names it.
- No runtime code, agent, skill or README changes. Low risk.

## Context
- **The epic:** `docs/public-prose/PLAN.md`, row PBP 3 (status `todo`), with `docs/public-prose/DEVLOG.md` beside it. The plan's Decisions bind the guide's voice: second person, every claim backed by the code or the config, written with the humanizer skill. Its "Docs to update" rows for step 3 are `docs/agents.md` (new), `tests/test_config_literals.py` (the guide joins `GLOBS`) and `CHANGELOG.md`. PBP-1 (#513) and PBP-2 (#506) are done. PBP-2 is the closest model: a new guide in `docs/`, a `GLOBS` entry, a test that the scan reads the guide (`test_the_dashboard_guide_is_scanned` in `tests/test_config_literals.py`), one changelog line under `### Changed`, a devlog entry, and the plan row set to `done <date> (#<issue>)`.
- **Agents:** 14 files in `.claude/agents/`: `intake.md`, `spec-writer.md`, `builder.md`, `prose-writer.md`, `reviewer-code.md`, `reviewer-spec.md`, `reviewer-adversarial.md`, `reviewer-mutant.md`, `reviewer-ux.md`, `reviewer-ui.md`, `reviewer-security.md`, `approver.md`, `recheck.md`, `conflict-resolver.md`. The pipeline, with each stage's model key and when it runs, is the code block under `## The pipeline` in `.claude/skills/factory/SKILL.md`. Reviewer selection comes from `routing` and `surface_reviewers` in `factory/config.json`, applied by `job route` and named per round by `job next` (`factory/lib/`). PR body and tour run on `general-purpose` agents with the `pr-body` skill and the outside `pr-tour` skill (see the pr-body and pr-tour prompts in the factory skill). They have no agent file.
- **Skills:** four folders in `.claude/skills/`: `factory`, `plan-epic` (scripts `sync-issues.py`, `convert-table.py`), `add-step` (script `next-number.py`), `pr-body`. Outside skills: `humanizer` (prose-writer), `pr-tour` (the tour), and the two grilling skills that plan-epic calls, `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling` (`.claude/skills/plan-epic/SKILL.md`, step 1).
- **Commands:** the usage docstring at the top of `factory/bin/job` lists the subcommands: queue, create, advance, feedback, reject, brain-add, owners, brief-add, route, pr-body, merge, sync-base, resolve-check, next, sync, summary, archive (four forms), unarchive. The other scripts are `factory/bin/gate`, `factory/bin/preflight`, `factory/bin/dashboard`, `.claude/skills/plan-epic/scripts/sync-issues.py` and `.claude/skills/add-step/scripts/next-number.py`.
- **Job folder:** the fenced block under `## Files` in `.claude/skills/factory/SKILL.md`. Its lines that start with `<repo>/factory/jobs/<job-id>/` name `job.json`, `issue.md`, `intake.md`, `spec.md`, `build.md`, `brief-add.md`, `prose.md`, `round-<N>/checks.md`, `round-<N>/review-<r>.md`, `decision-<N>.md`, `pr-body.md`, `pr-tour/`, `recheck.md`, `resolver-<k>.md`, `feedback-<k>.md`, `rejection.md`, `events.jsonl`. The `<repo>/.worktrees/<job-id>/` line is the worktree.
- **Tests:** `factory/checks.sh`, `tests/run.py` (one worker per CPU, `FACTORY_TEST_JOBS`), the fake `gh` in `tests/harness.py`, the browser tests `tests/test_dashboard_browser*.py` that need `agent-browser`, and the file prefixes in `docs/adr/0012-tests-are-grouped-by-what-they-run.md`. `AGENTS.md` `## Checks` states the same facts in short.
- **Test patterns:** the `test_repo_*` files (`tests/test_repo_guards.py`, `tests/test_repo_layout.py`, `tests/test_repo_links.py`) read the repo from `Path(__file__).resolve().parents[1]` and are plain `unittest` tests. `tests/test_repo_layout.py` fails on a test file without a known prefix, and `test_repo_` is one.
- **Config:** `docs/agents.md` is already in `prose_paths` in `factory/config.json`, so the prose-writer owns it. `tests/test_config_literals.py` fails on a config value written bare in a scanned file. Its docstring lists the scanned files.

## Requirements
1. `docs/agents.md` exists (the prose-writer writes it from the Docs brief) with these sections in order: the stages, the skills, the job folder, the commands and the tests.
2. The stages part has one section per stage in pipeline order: intake, spec, build, prose, gate, review, approve, the PR extras (PR body, tour, recheck), merge, sync-base. Each section names the agent file as a code span with its full path (for example `` `.claude/agents/intake.md` ``), or says the stage runs from a skill (PR body, tour) or a script (gate, merge). It also names the config key that sets the model, never its value, what the stage reads, the file it writes and that file's first line where it has one.
3. The review section has one paragraph per reviewer (code, spec, adversarial, mutant, ux, ui, security), each saying when that reviewer runs. Sync-base covers the conflict-resolver and `job resolve-check`.
4. The skills part has a table of the four skills in `.claude/skills/`, each name as a code span (`` `factory` ``, `` `plan-epic` ``, `` `add-step` ``, `` `pr-body` ``), with who runs it and when. Below it, the outside skills: humanizer, pr-tour and the two grilling skills.
5. The job-folder part has one line per entry of the `## Files` block of `.claude/skills/factory/SKILL.md` under `<repo>/factory/jobs/<job-id>/`. Each entry appears as a code span exactly as the block writes the part after `<job-id>/` (for example `` `round-<N>/checks.md` ``, `` `pr-tour/` ``). One more line covers the worktree.
6. The commands part has one line per subcommand in the usage text of `factory/bin/job`. Each line holds a code span that starts with `job <subcommand>` (such as `` `job archive --all` ``), says what it does and who runs it: the owner, the orchestrator or an agent. Then one line each for `gate`, `preflight`, `dashboard`, `sync-issues.py` and `next-number.py`.
7. The tests part says how to run the tests (`bash factory/checks.sh`, `tests/run.py`, `FACTORY_TEST_JOBS`, the fake `gh`, `agent-browser` for the browser tests) and where a new test goes, by the prefixes of ADR 12, with a link to that ADR.
8. New `tests/test_repo_agents_doc.py` builds four lists from the sources, never from a copied list:
   - the agent paths `.claude/agents/<file>.md` for each file in that folder
   - the folder names in `.claude/skills/`
   - the subcommands from the `job` usage text: the word after `job ` on each usage line of the docstring at the top of `factory/bin/job`
   - the job-folder entries: the path after `<repo>/factory/jobs/<job-id>/` on each line of the fenced block under `## Files` in `.claude/skills/factory/SKILL.md`

   It reads the code spans of `docs/agents.md`. An agent path, a skill name or a job-folder entry counts as named when it is the whole text of one span. A subcommand counts as named when a span starts with `job <subcommand>`, followed by the end of the span or a space. The test exposes one module-level function that takes the page text and returns what is missing. Its tests check that:
   - the real page misses nothing
   - each source list is non-empty, and the subcommands include `archive` and `unarchive`
   - the page with one agent's span removed reports that agent
   - the page with every `job archive` span removed reports `archive`
9. `tests/test_config_literals.py` adds `"docs/agents.md"` to `GLOBS`, names it in the module docstring's list of scanned files, and gets a test that `files()` includes `docs/agents.md`, the same way `test_the_dashboard_guide_is_scanned` does. If the finished guide trips the scan on a kept default, the entry goes in `tests/config_literals.allow` in the allow file's format.
10. `CHANGELOG.md`: one line under `## Unreleased` → `### Changed`, in the style of the PBP-2 line: a new guide, `docs/agents.md`, covers the stages, agents, skills, job folder, commands and tests, and a test keeps it complete. It links issue #507.
11. `docs/public-prose/PLAN.md`: only the Status cell of row PBP 3 changes, to `done <date> (#507)` in the form the PBP 1 and 2 rows use. The step text stays as written.
12. `docs/public-prose/DEVLOG.md`: one dated entry at the end, `## <date>: PBP-3, the agents and skills guide`, saying what was built, what the test reads, and anything the builder or a review found where the code differs from the docs.
13. No brain note is named, quoted or linked in any file this job changes, the PR text or a commit.

## Files
- docs/agents.md
- tests/test_repo_agents_doc.py
- tests/test_config_literals.py
- tests/config_literals.allow
- CHANGELOG.md
- docs/public-prose/PLAN.md
- docs/public-prose/DEVLOG.md

## Docs brief
### docs/agents.md
- **Opening:** a short intro, in second person, saying the page is the reference behind the README's stages. It covers what each agent does, the skills, what a job folder holds, every command and how the tests are laid out. Name config keys, never their values. Write "the owner", never a name.
- **Stages (one `##` or `###` section each, in this order):** intake, spec, build, prose, gate, review, approve, PR extras, merge, sync-base. Take each fact from the `## The pipeline` block and the stage sections of `.claude/skills/factory/SKILL.md`, the agent files and `factory/bin/job`. Each section states:
  - **intake:** `` `.claude/agents/intake.md` ``, model key `models.intake`. Reads `issue.md`, `factory/project.md` and the code. Writes `intake.md`, whose first line is `DECISION: ACCEPT`, `NEEDS-INFO` or `REJECT`, with risk and surfaces. The decision is posted as an issue comment. `job route` then turns risk and surfaces into the job's reviewers through `routing` and `surface_reviewers`.
  - **spec:** `` `.claude/agents/spec-writer.md` ``, `models.spec-writer`. Reads `issue.md`, `intake.md` (its Scope binds), the project docs and the code. Writes `spec.md`, which starts with its title, with `## Files`, `## Docs brief` and tagged acceptance criteria. `job owners` sorts its files into prose and build owners.
  - **build:** `` `.claude/agents/builder.md` ``, `models.builder`. Reads `spec.md` and works in the worktree. Commits and pushes, and the first push opens a draft PR. Writes `build.md`, first line `STATUS: READY` or `BLOCKED`. Passes facts for prose files with `job brief-add`. Never edits a `prose_paths` file.
  - **prose:** `` `.claude/agents/prose-writer.md` ``, `models.prose-writer`. Runs only in a round with prose work. Reads the spec's Docs brief and `brief-add.md`. Writes the prose files with the humanizer skill and `prose.md`, first line `STATUS: READY` or `BLOCKED`.
  - **gate:** a script, `factory/bin/gate`, no agent and no model. Runs `factory/checks.sh` in the worktree and writes `round-<N>/checks.md`, first line `GATE: PASS` or `GATE: FAIL`. A FAIL is a fix pass in the same round, up to `max_fix_passes`, then `needs-human`.
  - **review:** the reviewers run in parallel. The orchestrator waits for all of them. Each writes `round-<N>/review-<r>.md`, first line `VERDICT: PASS` or `VERDICT: CHANGES`. Model keys come from `routing` (by risk) and `surface_reviewers` (by surface). `job next` names each round's reviewers, all of them in round 1 and fewer in a later round that changed only prose. Then one paragraph per reviewer, each with its agent file path and when it runs:
    - code (`` `.claude/agents/reviewer-code.md` ``): always.
    - spec (`` `.claude/agents/reviewer-spec.md` ``): always.
    - adversarial (`` `.claude/agents/reviewer-adversarial.md` ``): always.
    - mutant (`` `.claude/agents/reviewer-mutant.md` ``): when routed, and only in a job with tests.
    - security (`` `.claude/agents/reviewer-security.md` ``): on the security surface.
    - ux (`` `.claude/agents/reviewer-ux.md` ``) and ui (`` `.claude/agents/reviewer-ui.md` ``): only with a frontend.

    Take what each one checks from its own file. A `[build]` finding goes back to the builder, and only `[prose]` findings go to the prose-writer.
  - **approve:** `` `.claude/agents/approver.md` ``, `models.approver`. Reads the spec, the gate and the reviews. Writes `decision-<N>.md`, first line `DECISION: APPROVE` or `ESCALATE`. APPROVE adds the approved label. ESCALATE parks the job in `needs-human`. A branch that touches `protected_paths` or `escalate_paths` is always escalated.
  - **PR extras:** PR body runs on a general-purpose agent with the `pr-body` skill, `pr_body.model`, when `pr_body.enabled` is on. It writes `pr-body.md`, and `job pr-body` posts it after the leak, secret and private-value checks. Tour runs on a general-purpose agent with the outside `pr-tour` skill, `pr_tour.model`, when the PR changes more than `pr_tour.when_files_over` files. It writes `pr-tour/`. Recheck is `` `.claude/agents/recheck.md` ``, `recheck.model`, when `recheck.enabled` is on. It runs last and writes `recheck.md`, a FOLLOW-UP, SKIP and DONE report for the owner. It never decides or moves the job (ADR 15). None of the three blocks the job.
  - **merge:** the owner merges on GitHub by default, and `job queue` then moves the job to `merged`. When `auto_merge.enabled` is on, only `job merge` merges, and only a safe PR (ADR 4, ADR 6). No agent and no model.
  - **sync-base:** `job sync-base` merges the base into an approved or needs-human branch, gates and pushes it, and never merges the PR. On a small conflict it exits with a SMALL-CONFLICT line and `` `.claude/agents/conflict-resolver.md` `` (`conflicts.model`) makes one merge commit and writes `resolver-<k>.md`. `job resolve-check` checks that commit, gates it, pushes it and sends it to review, or to prose when it fixes a public prose file.
- **Skills:** a table with columns skill, who runs it, when. Rows: `` `factory` `` (the owner, with `/factory run`, `/factory run <n>` or `/factory <anything>`. It is the orchestrator), `` `plan-epic` `` (the owner, to plan a whole epic and file its steps as issues. Uses `sync-issues.py`), `` `add-step` `` (the owner, to add one step to an epic plan. Uses `next-number.py`), `` `pr-body` `` (a general-purpose agent the orchestrator spawns at approve). Below the table, the outside skills: `humanizer` (the prose-writer), `pr-tour` (the tour agent), and the two grilling skills plan-epic calls, `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling`.
- **Job folder:** say `factory/jobs/` is gitignored runtime state, one folder per job id. Then one line per entry, each as a code span exactly as the factory skill's Files block writes it after `<job-id>/`: `` `job.json` ``, `` `issue.md` ``, `` `intake.md` ``, `` `spec.md` ``, `` `build.md` ``, `` `brief-add.md` ``, `` `prose.md` ``, `` `round-<N>/checks.md` ``, `` `round-<N>/review-<r>.md` ``, `` `decision-<N>.md` ``, `` `pr-body.md` ``, `` `pr-tour/` ``, `` `recheck.md` ``, `` `resolver-<k>.md` ``, `` `feedback-<k>.md` ``, `` `rejection.md` ``, `` `events.jsonl` ``. Each line says what writes the file and what it holds. Then one line on the worktree, `.worktrees/<job-id>/`, on the branch `<type>/issue-<n>-<slug>`.
- **Commands:** one line per `job` subcommand of the usage text in `factory/bin/job`, each with a code span starting `job <subcommand>` and who runs it. Owner: `job feedback`, `job reject`, `job archive` (all four forms: `<job>...`, `--all`, `--older-than <days>`, `--auto`), `job unarchive`, `job summary`. Orchestrator: `job queue`, `job create`, `job advance`, `job next`, `job route`, `job sync`, `job pr-body`, `job merge`, `job sync-base`, `job resolve-check`. Agent: `job brain-add` (spec-writer), `job owners` (spec stage), `job brief-add` (builder). Check each line against the usage text and the factory skill, which win over this list. Then one line each: `factory/bin/gate` (the orchestrator, through `job next`), `factory/bin/preflight` (the owner and the factory skill before a run), `factory/bin/dashboard` (the owner, link to `dashboard.md`), `sync-issues.py` (the owner or plan-epic, files and syncs a plan's issues), `next-number.py` (add-step, the next step number).
- **Tests:** run everything with `bash factory/checks.sh`, the same checks the gate and CI run. The unit tests run through `tests/run.py`, one worker per CPU. Set `FACTORY_TEST_JOBS` to change the count. They use a fake `gh` and never touch `factory/jobs/`. The dashboard browser tests need `agent-browser` on PATH (`npm install -g agent-browser`, then `agent-browser install`). Where a new test goes: the prefixes of ADR 12 (`test_stage_<stage>`, `test_cmd_<command>`, `test_gate` / `test_preflight` / `test_install` / `test_dashboard`, `test_config_<key>`, `test_agent_<agent>` / `test_skill_<skill>`, `test_repo_<what>`), helpers outside test files, and a link to `adr/0012-tests-are-grouped-by-what-they-run.md`. Mention that `tests/test_repo_agents_doc.py` fails when this page misses an agent, a skill, a `job` command or a job-folder file.
- Every relative link must resolve (`tests/test_repo_links.py`). Links are relative to `docs/`.

## Acceptance criteria
1. [prose] `docs/agents.md` has the stage sections in the order intake, spec, build, prose, gate, review, approve, PR extras, merge, sync-base, then skills, job folder, commands and tests. Verify: `grep -n '^##' docs/agents.md`
2. [prose] The review section has a paragraph for each of the seven reviewers with when it runs, and the page names each model key from the brief (`models.intake`, `routing`, `surface_reviewers`, `conflicts.model`, `pr_tour.model`, `pr_body.model`, `recheck.model`) and no model value. Verify: read `docs/agents.md`, and `python3 -m unittest tests.test_config_literals` passes
3. [prose] Every agent path, skill name, `job` subcommand and job-folder entry is named on the page as requirement 8 defines, including `job archive` and `job unarchive`. Verify: `python3 -m unittest tests.test_repo_agents_doc` passes
4. [prose] Every relative link in `docs/agents.md` resolves, including the one to ADR 12. Verify: `python3 -m unittest tests.test_repo_links` passes
5. [build] `tests/test_repo_agents_doc.py` reads its four lists from `.claude/agents/`, `.claude/skills/`, the usage docstring of `factory/bin/job` and the `## Files` block of `.claude/skills/factory/SKILL.md`, with no hard-coded list of names. Verify: read the file. Adding an empty `.claude/agents/zz-test.md` in a scratch copy makes `python3 -m unittest tests.test_repo_agents_doc` fail and name it
6. [build] The test's own cases show that removing one agent's span from the page and removing every `job archive` span each report the missing name. Verify: `python3 -m unittest tests.test_repo_agents_doc -v` lists and passes those cases
7. [build] `tests/test_config_literals.py` has `"docs/agents.md"` in `GLOBS`, names it in its docstring, and has a test asserting `files()` includes it. Verify: `grep -n 'docs/agents.md' tests/test_config_literals.py` shows the three, and `python3 -m unittest tests.test_config_literals` passes
8. [build] `CHANGELOG.md` has one new line under `## Unreleased` → `### Changed` about `docs/agents.md`, linking #507. Verify: `git diff origin/main -- CHANGELOG.md`
9. [build] Row PBP 3 in `docs/public-prose/PLAN.md` has Status `done <date> (#507)` and its other cells are unchanged, and `docs/public-prose/DEVLOG.md` ends with a dated PBP-3 entry. Verify: `git diff origin/main -- docs/public-prose/`
10. [build] No file outside the `## Files` list changes, and `README.md` is untouched. Verify: `git diff --name-only origin/main`

## Out of scope
- Any change to `README.md`. PBP-5 links the guide from the README and moves the preflight fast-forward detail into `docs/agents.md`.
- Any change to the agents, skills, scripts or `factory/lib/` the guide describes. Where the code differs from the docs, the guide describes the code, and the devlog notes the difference.
- Any change to `factory/config.json`, `AGENTS.md`, `GLOSSARY.md` or other prose files.
- A shared test helper module, or reusing the new test's parsing elsewhere.
- Checking each stage section's content (model keys, first lines) mechanically in the new test. It checks only the four name lists.
- The model values themselves, and screenshots or diagrams.

## Assumptions
- **Agent names are checked as full paths, `.claude/agents/<file>.md`.** "intake" is also a stage name and `intake.md` also a job-folder file, so a bare name would leave Done-when 2 untestable for some agents.
- **Names count only inside code spans, matched whole.** The task says only "named". Matching whole spans keeps `intake.md` the job file apart from `.claude/agents/intake.md`, and `factory` the skill apart from the word.
- **The commands part is not limited to the owner's commands.** It lists every subcommand, as Task 4 says. The who-runs-it split in the brief is a starting point that the usage text and the factory skill can correct.
- **Gate and merge have no agent file**, and PR body and tour run from skills on general-purpose agents. The guide says so, as intake ruled, rather than inventing a file.
- **The new test fails between the build and the prose stage**, because `docs/agents.md` doesn't exist until the prose-writer writes it. The gate runs after prose, as in PBP-1.
- **The changelog line goes under `### Changed`**, like PBP-2's guide line, since it is a docs addition with no config edit.
- **`tests/config_literals.allow` is listed** only in case the finished guide trips the literal scan on a kept default. If nothing trips it, it stays unchanged.
- **Follow-up proposal (not filed):** a later step could check that each stage section names its model key and first line, if the guide drifts.
