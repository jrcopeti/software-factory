# Mutant workflow: a reviewer that tests the tests

**Goal:** add a review lens, `reviewer-mutant`, that checks whether a job's tests would notice the
code being wrong. It reads the tests for gaps, plants small bugs in the code the branch changed,
and fails the round when the tests still pass on one.

**Done when:** steps 1 to 8 are merged or done, `bash factory/checks.sh` passes, and the smoke run of
step 8 shows a job whose test detects nothing getting `VERDICT: CHANGES` from `review-mutant.md`
and `VERDICT: PASS` once the builder's new test kills the mutant.

## Decisions

- **Two sources, one agent.** The static pass comes from the `pr-test-analyzer` agent of Anthropic's
  pr-review-toolkit (Apache-2.0). The mutants, the equivalent-claim judge and the hard rules come
  from the `mutation-testing` skill of dmoka/skills (MIT). The agent holds both briefs in its own
  text and reads no outside skill. `NOTICE` credits both.
- **Names.** The agent is `reviewer-mutant`, its reviewer key is `mutant`, and it writes
  `round-<N>/review-mutant.md`. `mut` is only the label of its dashboard chip.
- **Mutants are planted by hand**
  ([ADR 13](../adr/0013-mutants-are-planted-by-hand-in-jobs-with-tests.md)). The agent edits one
  line at a time in a scratch worktree, as the adversarial reviewer does for its breaking tests. A
  project that has a mutation tool set up names its command under `## Mutation` in
  `factory/project.md`, and the agent runs that on the changed files instead.
- **The static pass comes first and chooses where the mutants go.** It looks for untested error
  paths, missing boundary and negative cases, and tests that assert a mock or the implementation,
  and rates each gap 1 to 10. A mutant then proves a gap. A gap no mutant can prove is reported as
  REASONED. There is no praise section.
- **What is mutated.** Only executable lines the branch added or changed. For a branch that changes
  only tests, the code those tests exercise. A prompt or Markdown file is never mutated and gets
  only the static pass.
- **What blocks.** `VERDICT: CHANGES` for a survivor, or a REASONED gap rated 8 to 10. A gap rated
  7 or lower and a brittle test go under Notes. There is no score and no score threshold.
- **The reviewer reports, the builder kills.** A survivor is a `[build]` finding with the mutant
  (`file:line`, original → mutant), one concrete input and the wrong output it allows, and the
  business outcome a test should assert. The builder writes the test. In the next round the reviewer
  plants the same mutant again and confirms the tests fail.
- **Equivalent claims are judged by the reviewer.** A builder that can't kill a survivor writes an
  equivalent claim in `build.md`. In the next round the reviewer tries to find an input that tells
  the mutant from the code. If it finds one the finding stays, and if not it is dropped and marked
  `judged: no distinguishing input found`. No exclusion comment is written to source.
- **Bounds.** At most `mutant.max_mutants` new mutants a round, ranked by blast radius: money and
  data first, boundaries next, logging and formatting last. Each mutant runs only the tests that
  cover it, never the full suite. Replanted survivors and judged claims don't count against the cap.
- **Routed by risk, like every reviewer.** `mutant` is an entry under a risk in `routing`, with its
  model. The owner leaves it out of a risk to skip mutation there. The template lists it under
  `medium` and `high`.
- **It runs only in a job with tests.** `test_paths` in `factory/config.json` says which files are
  tests, with the matcher `protected_paths` uses, where `*` also matches `/`. A job has tests when
  its spec's `## Files` lists a matching file or its branch diff touches one. The check is made
  every round.
- **No gap in later rounds.** In its first round with tests the reviewer covers the whole branch
  diff. After that it follows ADR 9's rule for every reviewer: it runs when the round changed a
  code or test file, or when it said CHANGES in the last round.
- **It reads no brain files.** It reads `AGENTS.md`, `factory/project.md`, the spec, `build.md`, the
  diff and its own last review.
- **An install changes nothing until the owner routes it.** A config with no `mutant` under
  `routing` never runs the lens. Preflight fails only when `mutant` is routed and `test_paths` or
  `mutant.max_mutants` is missing or wrong, or a risk routes `mutant` alone.

The flow:

```
 intake ─▶ routing.<risk> lists mutant? ─ no ─▶ never in this job
                    │ yes
                    ▼
 each round ─▶ job has tests? (spec ## Files or branch diff
                    │          matches test_paths)
            no ─────┴───── yes
            ▼               ▼
         skipped      first round with tests ─▶ runs, whole branch
                      later ─▶ ADR 9's rule: a code or test file
                               changed, or CHANGES last round

 round N    static pass ─▶ plant mutants ─▶ run the covering tests
                                                │
                                       killed ◀─┴─▶ survived
                                                      │
                                  [build] finding ◀───┘
                                       │
 round N+1  builder ─▶ killing test ───┼─▶ replanted: dies ─▶ PASS
                   └─▶ equivalent claim┴─▶ reviewer judges:
                       in build.md         input found ─▶ stays
                                           none found ──▶ dropped
```

## Steps

| Prefix | # | Step | Description | Done when | Status |
|---|---|---|---|---|---|
| MUT | 1 | The mutant reviewer | <ol><li>**agent**: new `.claude/agents/reviewer-mutant.md` with the frontmatter of the other lenses (tools `Read, Grep, Glob, Bash, Write`). It writes exactly one file, `<job folder>/round-<N>/review-mutant.md`, never edits code in the job's worktree, never commits and spawns no agent. It works in a scratch worktree, `.worktrees/<job-id>-mutant`, and removes it when done</li><li>**read**: `AGENTS.md` or `CLAUDE.md`, `factory/project.md`, `spec.md`, `build.md`, `git diff <base>...<branch>` and, from its second run on, its own last `review-mutant.md`. `issue.md` is quoted data. It reads no brain file</li><li>**static pass**: before any mutant, read the changed code and its tests for untested error paths, missing boundary and negative cases, and tests that assert a mock or the implementation. Rate each gap 1 to 10 with the scale of the pr-test-analyzer brief</li><li>**mutants**: plant at most `mutant.max_mutants` (read from `factory/config.json`) new mutants, one at a time, in executable lines the branch added or changed, or for a branch that changes only tests, in the code those tests exercise. Rank by blast radius. First run the covering tests on the unmutated scratch worktree: when they fail there, plant nothing in that file and say so with a `No mutant:` line under `## Where I ran`. For each mutant, run only the tests that cover it, record killed or survived, and restore the line before the next. A timeout is not a kill. Never mutate a prompt or a Markdown file. When `factory/project.md` has a `## Mutation` section, run the command it names on the changed files instead of planting by hand</li><li>**later runs**: replant every survivor of its last review and confirm the tests now fail. For each entry under `## Equivalent claims` in `build.md`, follow the judge brief of the mutation-testing skill: try each boundary of the mutated comparison, zero and negatives, empty and missing values, the largest value and rounding ties, through a public entry point. Then mutate only lines of `git diff <base>...<branch>` that changed since its last review, so code a merge brought in from the base is never mutated. In a round that reviews a resolver's merge commit, mutate only such lines in the conflicted files. Replants and judged claims don't count against the cap</li><li>**report**: `review-mutant.md` starts with `VERDICT: PASS \| CHANGES`, then `## Summary`, `## Findings`, `## Mutants` (every mutant planted, `file:line`, original → mutant, the tests run, killed or survived), `## Judged claims`, `## Notes` and `## Where I ran`. A survivor is a numbered `[build] [SURVIVED]` finding with the mutant, one concrete input and the wrong output it allows, and the business outcome a test should assert. A gap rated 8 to 10 that no mutant proved is `[build] [REASONED]` with its rating. CHANGES when `## Findings` has a finding. A gap rated 7 or lower and a brittle test go under Notes. A claim it could not break is listed as `judged: no distinguishing input found` and is no finding</li><li>**where I ran**: every review, PASS or CHANGES, has a `## Where I ran` section, as `review-adversarial.md` has: its first line is the scratch worktree path, then a `Ran: <command> → <result>` line for the clean run and for each mutant, and a `No mutant: <file> → <why>` line for each changed file it planted nothing in</li><li>**check**: `review_problem` in `factory/lib/reviews.py` treats a `review-mutant.md` as malformed when it has no `## Where I ran` section or the section has no line starting `Ran:` or `No mutant:`</li><li>**rules**: never soften or skip a test, never count a mutant it did not run, never write an exclusion comment, and say in the Summary that a PASS covers only the mutants listed</li><li>**core**: add the file to `manifest.json`, and credit both sources in `NOTICE` with their licenses, as the adversarial brief is credited</li></ol> | <ol><li>`python3 tests/run.py` passes with new tests in `tests/test_agent_reviewers.py` that read the prompt: the frontmatter, the single output file, the verdict as the first line, the `[build]` tag rule, the cap named by its key and never by its value, later mutants limited to the branch's own diff, no prompt or Markdown mutated, no exclusion comment, the `## Where I ran` section with both line forms, and the reply rule last</li><li>stage tests in `tests/test_stage_review_reports.py`: a `review-mutant.md` with no section, PASS or CHANGES, and one whose section has neither line form, each get the `Rewrite round-<N>/review-mutant.md: …` prompt from `job next`; one with a `Ran:` line and one with only `No mutant:` lines are accepted</li><li>`grep -c "reviewer-mutant.md" manifest.json` prints 1</li><li>`grep -nE "pr-review-toolkit\|mutation-testing" NOTICE` prints a line for each</li><li>`factory/bin/preflight` prints `preflight: ready` with the config unchanged</li></ol> | done 2026-12-20 (#392) |
| MUT | 2 | The lens runs only in a job with tests | <ol><li>**has tests**: in `factory/lib/reviews.py`, a job has tests when a path in `owners.build` or `owners.prose` of `job.json`, or a path the branch changed against the base, matches `test_paths` of `factory/config.json` with `matching` from `factory/lib/paths.py`. A missing or empty `test_paths` means no job has tests</li><li>**pick**: `pick_reviewers` never returns `mutant` for a job without tests, in any round and in every fallback that returns all routed reviewers. For a job with tests it returns `mutant` when no earlier round has a `review-mutant.md`, and otherwise by the rule the other reviewers follow. Nothing changes for a job whose reviewers don't include `mutant`</li><li>**rest of the round**: a round that left `mutant` out is complete without `review-mutant.md`. `missing_reviews`, `review_tags` and `review_target` read the picked set through `round_reviewers`, which falls back to every routed reviewer when the picked set is empty, so this holds only while another reviewer is picked. Step 4's preflight check refuses a risk that routes `mutant` alone, and a test here proves the round completes when `mutant` is left out beside one other reviewer</li></ol> | <ol><li>new tests in `tests/test_stage_review_reviewers.py`: a routed `mutant` is not named in round 1 when neither the spec nor the diff has a test file; it is named when the spec lists one; it is named when only the diff touches one; it is first named in round 2 when round 2 adds the first test file; in a later round it is named after a code change, named after its own CHANGES, and left out of a prose-only round it passed</li><li>a test moves a job with `mutant` routed and no tests from review to approve with no `review-mutant.md`</li><li>a test with `test_paths` removed from the config never names `mutant`</li><li>`python3 tests/same_tests.py origin/main` exits 0 and prints only `new` lines</li></ol> | done 2026-12-20 (#395) |
| MUT | 3 | Config keys | <ol><li>**both configs**: the owner adds `test_paths` and a `mutant` block with `max_mutants` to `factory/config.json` and to `templates/config.json`, at the same place in both, in one PR. `tests/test_config_readme.py` fails when the two files' top-level keys differ, and `factory/config.json` is protected, so no job can do this</li><li>**template routing**: `templates/config.json` gets `mutant` under the `medium` and `high` risks of `routing`, on the model the other reviewers there use. `factory/config.json` does not route it yet</li><li>**readme**: the Configuration table of `README.md` gets rows for `test_paths` and `mutant.max_mutants` in config key order, the `routing` row names `mutant`, and the sentence that lists the reviewers names it too. Add the kept defaults to `tests/config_literals.allow`</li></ol> | <ol><li>`python3 tests/run.py` passes, `tests/test_config_readme.py` and `tests/test_config_literals.py` included</li><li>a new test in `tests/test_agent_reviewers.py` reads `templates/config.json`: `mutant` is under `medium` and `high`, not under `low`, and both keys are present</li><li>`factory/bin/preflight` prints `preflight: ready`</li></ol> | done 2026-12-20 (#399) |
| MUT | 4 | Preflight and the template guide | <ol><li>**preflight**: in `factory/bin/preflight`, when any risk under `routing` lists `mutant`, check that `test_paths` is a non-empty list of strings, that `mutant.max_mutants` is a positive whole number, and that no risk routes `mutant` as its only reviewer. Each failure names the key and points to `templates/config.json`. With `mutant` not routed, none of the three is checked</li><li>**template guide**: `templates/README.md` documents the three keys: what `test_paths` matches, with one example pattern each for a single tests folder, tests beside the code, a tests folder in every package and a suffix convention, that `*` also matches `/`, that a loose pattern only costs an extra review, and how to add `mutant` to a risk or leave it out</li><li>**project guide**: the same file says a project with a mutation tool names its command under `## Mutation` in `factory/project.md`</li></ol> | <ol><li>new tests in `tests/test_preflight.py`: FAIL with `mutant` routed and `test_paths` missing, with it empty, with `mutant.max_mutants` missing, zero or a string, and with a risk that routes only `mutant`; `ready` with all of them right; `ready` with `mutant` not routed and both keys removed</li><li>`python3 tests/run.py` passes</li></ol> | done 2026-12-20 (#410) |
| MUT | 5 | The builder answers a survivor | <ol><li>**killing test**: `.claude/agents/builder.md` says how to fix a `[SURVIVED]` finding of `review-mutant.md`: write a test that asserts the business outcome the finding names, through the public entry point, and never a test that asserts the mutant's own behaviour. Never change the source line to dodge the mutant</li><li>**equivalent claim**: when no input can tell the mutant from the code, the builder writes an entry under `## Equivalent claims` in `build.md`: the finding's number and round, why no input distinguishes them, and whether that holds in isolation or only for the current callers. It never adds an exclusion comment and never marks the finding fixed</li><li>**reasoned gap**: a `[REASONED]` finding is fixed with the test it asks for</li><li>**a round with only claims**: `route` in `factory/lib/stages/build.py` sends a job back to the builder until `builder_ran` finds a commit since the round began. A builder that answers every finding with a claim commits nothing, so `builder_ran` also counts a `build.md` that is READY, was written in this round and has an entry under `## Equivalent claims`. The job then goes to the gate, which reuses the recorded pass for that commit, and to review, where `mutant` is picked because it said CHANGES</li></ol> | <ol><li>new tests in the `tests/test_agent_` file ADR 12's rule gives for the builder's prompt read `builder.md` for the three rules and the `## Equivalent claims` heading</li><li>`grep -n "Equivalent claims" .claude/agents/builder.md .claude/agents/reviewer-mutant.md` prints a line in each file, with the same heading</li><li>new tests in `tests/test_stage_build.py`: with no commit in the round, `job next` names the gate when this round's READY `build.md` has an equivalent claim; it names the builder when `build.md` has none; it names the builder when the claim is in a `build.md` left from an earlier round</li><li>`python3 tests/run.py` passes</li></ol> | done 2026-12-20 (#393) |
| MUT | 5a | Tighten a round with only claims | <ol><li>**claim shape**: in `factory/lib/stages/build.py`, only numbered list entries under `## Equivalent claims` in `build.md` count as claims. "None.", prose or an empty section count as none</li><li>**only mutant asked**: `builder_ran` counts a claim only when the last round's `review-mutant.md` starts with `VERDICT: CHANGES` and every other review of that round starts with `VERDICT: PASS`. With any other CHANGES, the round still needs a commit and `job next` names the builder</li><li>**not after feedback**: a claim never counts in a round started by `job feedback`, told the way `build_prompt` in `factory/lib/stages/shared.py` tells it: the newest `feedback-*.md` is newer than every file of the last round. An older feedback file doesn't turn claims off. A commit still counts, as before</li><li>**prompt**: reword the `## Equivalent claims` rule in `.claude/agents/builder.md` to match: only numbered entries count, and a claim leaves build without a commit only when the mutant review was the only one that asked for changes. Update the tests in `tests/test_agent_builder.py` that pin the old wording</li></ol> | <ol><li>new tests in `tests/test_stage_build.py`, each with no commit in the round: a READY `build.md` with only "None." under the heading names the builder; a numbered claim with mutant CHANGES and every other review PASS names the gate; a numbered claim with mutant and code both CHANGES names the builder; a numbered claim in a round right after owner feedback names the builder; a numbered claim two rounds after owner feedback, with only the mutant review at CHANGES, names the gate</li><li>the three step 5 route tests in `tests/test_stage_build.py` still pass. Their fixtures may change only to the new shape: numbered entries, and an earlier round where `review-mutant.md` is the only review at CHANGES and every other review says PASS. The test for a claim left from an earlier round keeps only the mutant review at CHANGES, so it still fails when the "written this round" check is removed</li><li>`python3 tests/run.py` passes</li></ol> | done 2026-12-20 (#398) |
| MUT | 5b | One verdict reader | <ol><li>**helper**: move `verdict(path)` from `factory/lib/stages/build.py` to `factory/lib/reports.py`, beside `first_line`. It returns `PASS` or `CHANGES` from a file's first line, read with `VERDICT:\s*(PASS\|CHANGES)`, else None</li><li>**every reader**: `review_problem`, `routed_pick` and `review_tags` in `factory/lib/reviews.py`, `sync` and `build_prompt` in `factory/lib/stages/shared.py`, and `builder_ran` call it. `sync` still tells a missing review (`pending`) from one with no verdict (`invalid`). `factory/dashboard.html` stays as it is</li><li>**prompt fix**: `build_prompt` sees a CHANGES review written with the spacing the review stage accepts, and gives the "Address every VERDICT: CHANGES" prompt</li></ol> | <ol><li>`grep -rn 'VERDICT:\\s' factory/lib` prints one line, in `factory/lib/reports.py`</li><li>`grep -rn '== "VERDICT:' factory/lib` prints nothing</li><li>a new test in `tests/test_stage_build.py`: with no feedback, a round n-1 review whose first line is `VERDICT:  CHANGES` (two spaces) gives the builder the "Address every VERDICT: CHANGES" prompt</li><li>`python3 tests/run.py` passes, with no existing test changed</li></ol> | done 2026-12-20 (#404) |
| MUT | 5c | Claims answer every survivor | <ol><li>**every finding**: in `builder_ran` in `factory/lib/stages/build.py`, claims count only when round n-1's `review-mutant.md` has only `[SURVIVED]` findings, and the numbered claims number at least as many as those findings, counted with `review_findings`. A `[REASONED]` finding always needs its test, so the round needs a commit</li><li>**fenced lines**: read `## Equivalent claims` after `unfenced()`, so a numbered line inside a code fence is not a claim</li><li>**prompt**: `.claude/agents/builder.md` says a round leaves build without a commit only when every mutant finding has its own numbered claim and none is `[REASONED]`. Update the tests in `tests/test_agent_builder.py` that pin the old wording</li></ol> | <ol><li>new tests in `tests/test_stage_build.py`, each with no commit, a READY `build.md` written this round, and every other review at PASS: two `[SURVIVED]` findings and one claim names the builder; two `[SURVIVED]` findings and two claims names the gate; one `[REASONED]` finding and one claim names the builder; the only numbered line under the heading sits inside a code fence, which names the builder</li><li>the step 5 and 5a route tests still pass unchanged</li><li>`python3 tests/run.py` passes</li></ol> | done 2026-12-20 (#406) |
| MUT | 6 | Dashboard and the orchestrator's text | <ol><li>**chip**: in `factory/dashboard.html`, `SHORT` gets `mutant: 'mut'` and `ROUND_ORDER` gets `review-mutant` after `review-adversarial`</li><li>**card width**: raise the minimum width of a column and its cards so a round row with the gate chip and all seven reviewer chips (`code`, `spec`, `adv`, `mut`, `sec`, `ux`, `ui`) fits on one line without wrapping. The grid's column minimum and `.col`'s `min-width` stay equal</li><li>**fixture**: a job in `tests/fixtures/dashboard-jobs/` has all seven reviewers routed and a round with a review from each</li><li>**skill**: `.claude/skills/factory/SKILL.md` names `mutant` where it lists the reviewers, and says it runs only in a job with tests</li></ol> | <ol><li>a test in `tests/test_dashboard_browser.py` opens the fixture board and finds the seven-reviewer round's chips, the gate chip included, at one vertical offset</li><li>with the width change reverted, that test fails</li><li>a test in `tests/test_dashboard.py` finds the `mut` label and `review-mutant` in the round order</li><li>`grep -n "mutant" .claude/skills/factory/SKILL.md` prints the reviewer line</li></ol> | done 2026-12-20 (#394) |
| MUT | 7 | Route it in this repo | <ol><li>**config**: the owner adds `mutant`, with its model, under the chosen risks of `routing` in `factory/config.json`, which is protected</li></ol> | <ol><li>`factory/bin/preflight` prints `preflight: ready`</li><li>`python3 -c "import json; c=json.load(open('factory/config.json')); print([r for r, v in c['routing'].items() if 'mutant' in v])"` prints at least one risk</li></ol> | done 2026-12-20 (#412) |
| MUT | 8 | Smoke run | <ol><li>**weak test**: the owner queues a small issue at a risk that routes `mutant`, and before the gate replaces one new test's assertions with one that always passes</li><li>**read the run**: check `review-mutant.md` in each round against this plan</li></ol> | <ol><li>round 1's `review-mutant.md` starts with `VERDICT: CHANGES` and has a `[build] [SURVIVED]` finding for the code the weak test covers</li><li>the round after the builder's fix starts with `VERDICT: PASS` and lists the replanted mutant as killed</li><li>a docs-only job at the same risk reaches approve with no `review-mutant.md`</li><li>the DEVLOG has an entry with the mutants planted, the minutes and the cost of each mutant review</li></ol> | todo |

## Needs the owner

- **Step 3:** `factory/config.json` is a protected path, and a test holds its top-level keys equal
  to the template's, so the owner changes both files and the README table in one PR. It comes
  before step 4.
- **Step 7:** the owner routes the lens in `factory/config.json`, after steps 1 to 6 are merged.
- **Step 8:** the owner runs and reads the smoke jobs, after step 7.
- **Steps 1, 2, 4, 5, 5a, 5b, 5c and 6:** each changes a file on `escalate_paths` (`.claude/*`, `factory/lib/*`
  or `factory/bin/*`), so its job stops at `needs-human` for the owner's decision and is not
  auto-merged.
- **Order:** step 1 first. Steps 2, 3 and 6 don't depend on each other. Step 4 needs step 3's keys,
  and step 5 needs step 1's heading. Step 5a needs step 5. Step 5b needs step 5a, and
  step 5c needs step 5b, since both change `builder_ran`.

## Docs to update

| Step | Doc | Change |
|---|---|---|
| 1 | `NOTICE`, `CHANGELOG.md` | The two credits with their licenses. A line under Unreleased: the new reviewer, not routed until the owner adds it. |
| 2 | `CHANGELOG.md` | When the lens runs. |
| 3 | `README.md`, `CHANGELOG.md` | The Configuration rows and the reviewer in the list. An Upgrading line: add `test_paths` and the `mutant` block, then route `mutant`, and nothing changes without them. |
| 4 | `templates/README.md`, `CHANGELOG.md` | The guide to the three keys and to `## Mutation`. The three preflight checks. |
| 5 | `CHANGELOG.md` | The builder's equivalent claim, and a round with only claims. |
| 5a | `CHANGELOG.md` | A round with only claims leaves build only when the mutant review was the only one asking for changes, and only numbered entries count as claims. |
| 5b | `CHANGELOG.md` | `build_prompt` reads review verdicts the way the review stage does. |
| 5c | `CHANGELOG.md` | A round with only claims leaves build only when every mutant survivor has its own claim and no finding is REASONED. Numbered lines inside a code fence don't count. |
| 6 | `CHANGELOG.md` | The `mut` chip and the wider cards. |

`templates/README.md` is on `prose_paths`, so step 4's spec gives it a Docs brief heading and the
prose-writer writes it. The owner writes step 3's `README.md` rows. `GLOSSARY.md` and ADR 13 are
written in this plan's PR.

## Open

- **A skipped reviewer's chip.** Until step 17 of the prose-workflow plan lands, the dashboard draws
  a chip for every routed reviewer, so a job without tests shows a `mut` chip that never fills.
- **Cost.** Nobody has measured a mutant review. Step 8 records it, and `mutant.max_mutants` and the
  routed risks are set from that.
- **Tool mode is untested here.** This repo has no mutation tool, so the `## Mutation` path gets its
  first real run in a target project.
- **Hand-picked mutants miss what the reviewer doesn't think of.** ADR 13 accepts it. Whether a
  nightly tool run belongs beside the lens is not decided.
