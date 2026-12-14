# Prose workflow: each round runs only the work it has

**Goal:** a factory round runs only the agents that have work. One script decides which, from
facts it can read (criterion and finding tags, `owners`, `brief_add`, the gate result, the files
changed). The orchestrator spawns what that script prints. The spec is checked before build, the
reviewers tag their findings, `checks.sh` runs once per commit, and a gate failure costs a fix pass,
not a round. This fixes what jobs 072 (step 34, #243) and 073 (step 34a, #245) showed.

**Done when:** steps 1 to 8 are merged and the three smoke runs in step 9 pass, each reaching
`approved` or `merged` with no refusal the orchestrator had to work around.

## Decisions

- **Each round runs only the work it has** ([ADR 9](../adr/0009-each-round-runs-only-the-work-it-has.md)).
  The ADR has the workflow diagram, the route table and the `checks.sh` budget.
- **`job next <id>` is the only route.** `advance` calls the same function and refuses any other
  target. The orchestrator never probes `advance` to learn the route.
- **Tags, never guesses.** Criteria carry `[build]` or `[prose]` (step 34a), and so does every
  review finding. Nothing is routed from a path found in free text, so step 34a's `mentions_path`
  gate-failure rule goes.
- **The prose-writer runs only with prose work:** round 1 of a job with prose files, a `[prose]`
  finding from the last round, or a `brief-add` fact from this round. This replaces 34a's "every
  round". When it is skipped, the last `prose.md` ticks stand, and the spec reviewer re-checks
  every `[prose]` criterion each round.
- **No jobs from before step 34 run again,** so the path for jobs without `owners` and the "a spec
  with no tagged criteria passes" allowance go.
- **The spec check is mechanical:** exact tags, a `Verify:` clause on every criterion, `[prose]`
  criteria only with prose files and at least one with them, and `## Files` agreeing with the Docs
  brief. No judgement agent. A refusal resumes the spec-writer once, as today.
- **One full `checks.sh` per commit:** the builder's stop hook runs it and records the result by
  sha, the gate reuses a PASS for the same sha, and the prose-writer never runs it.
- **A gate failure is a fix pass inside the round,** up to `max_fix_passes`. Rounds count review
  rounds only.
- **The prose-writer fixes stale claims:** a claim in its `prose.files` that the branch makes false
  is fixed, even when the brief doesn't name it.
- **Each step runs alone,** with no other job in flight: every step but 9 changes `factory/bin/job`
  or an agent prompt, and the running factory is main's code.
- **Steps 33 and 33a are not part of this epic.**

## Steps

| # | Step | Description | Done when | Not done | Status |
|---|---|---|---|---|---|
| 1 | Legacy out | (a) **code**: remove the path for jobs without `owners` from `factory/bin/job`: `docs_brief_files`, the build.md `## Docs brief` branch in `advance build → gate` and `build → prose`, `check_path`'s `spaces` mode, and `cmd_brief_add`'s refusal that points a job without `owners` to build.md's `## Docs brief`. `advance` from `build`, `prose`, `gate` or `review` refuses a `job.json` with no `owners` key, saying the job was specced before step 34 and must be rejected and filed again<br>(b) **prompts**: remove every sentence about jobs without `owners` from `.claude/agents/builder.md`, `.claude/agents/prose-writer.md`, `.claude/skills/factory/SKILL.md` and `factory/conventions.md`<br>(c) **tests**: delete the tests for the old path in `tests/test_prose.py`, and give every fixture in `tests/test_prose.py` and `tests/test_resolve.py` an `owners` key | (a) `grep -n -E "docs_brief_files\|spaces=" factory/bin/job` prints nothing<br>(b) a test drives `job advance <id> gate` on a `job.json` without `owners` and gets a refusal naming step 34, with `job.json` unchanged<br>(c) `grep -rn -i -E "without .?owners\|no .?owners.? key" .claude factory/conventions.md` prints nothing<br>(e) `grep -n "build.md's .## Docs brief" factory/bin/job` prints nothing<br>(d) `bash factory/checks.sh` passes | | todo |
| 2 | Spec check | (a) **tags**: `advance spec → build` refuses a numbered item under `## Acceptance criteria` that doesn't start with exactly `[build]` or `[prose]`, naming the item number and the tag it found (or none). The allowance for a spec with no tagged criteria goes<br>(b) **owners**: it refuses a `[prose]` criterion when `owners.prose` is empty (retag it `[build]` or add the file to `## Files` and the Docs brief), and a job whose `owners.prose` is non-empty with no `[prose]` criterion<br>(c) **verify**: it refuses a criterion with no `Verify:` clause, naming its number<br>(d) **atomic**: a refused spec saves nothing to `job.json`<br>(e) **prompt**: `.claude/agents/spec-writer.md` states the tag, `Verify:` and owner rules in the criterion format | (a) one test per refusal through the `job` CLI: a missing tag, `[Prose]`, `[docs]`, `[prose]` with empty `owners.prose`, prose files with no `[prose]` criterion, a criterion with no `Verify:`; each names the item and leaves `job.json` bytes unchanged<br>(b) a spec meeting every rule advances to `build`<br>(c) `grep -n "Verify:" .claude/agents/spec-writer.md` prints the format line<br>(d) `bash factory/checks.sh` passes | | todo |
| 3 | Tagged findings | (a) **contract**: every reviewer prompt (`reviewer-code`, `reviewer-spec`, `reviewer-adversarial`, `reviewer-security`, `reviewer-ui`, `reviewer-ux`) writes each finding as a numbered line starting with `[build]` or `[prose]` (`[prose]` when the fix lies only in files in `owners.prose`), under `## Findings`, or `## Caused by this change` for the adversarial reviewer<br>(b) **malformed**: `job` counts a `VERDICT: CHANGES` review as malformed when it has no tagged finding, or a finding whose tag isn't exactly `[build]` or `[prose]`. It takes the existing malformed-review path (resume, respawn, then needs-human)<br>(c) **ticks**: `reviewer-spec` re-checks every `[prose]` criterion against the branch each round, and files a `[prose]` finding for one that no longer holds | (a) tests through the `job` CLI: a CHANGES review with an untagged finding, with `[docs]`, and with no findings is malformed; one with tagged findings is not; a PASS review with no findings is not<br>(b) `grep -c "\[build\]" .claude/agents/reviewer-*.md` prints at least 1 for each reviewer<br>(c) `bash factory/checks.sh` passes | | todo |
| 4 | job next | (a) **command**: new `factory/bin/job next <id>` prints the next stage and the agents to spawn for it (for example `prose: prose-writer`, or `review:` and every routed reviewer; step 7 narrows the reviewers), changes nothing and exits 0. It is listed in `--help`<br>(b) **table**: the route follows ADR 9: from `build`, prose when the round has prose work, else gate; after review CHANGES, build when there is a `[build]` finding or owner feedback, prose when there are only `[prose]` findings (a new `review → prose` transition that starts the next round), approve when every review passed. Prose work is round 1 of a job with prose files, a `[prose]` finding from the last round, or a `brief-add` fact from this round<br>(c) **one function**: `advance` calls the same route function and refuses any target it didn't pick, naming what `job next` prints<br>(d) **orchestrator**: `.claude/skills/factory/SKILL.md` runs `job next` after each agent returns and spawns what it prints; the text about reading a refusal that names the other target goes<br>(e) **prose every round goes**: the prose-writer prompt says it runs only in rounds with prose work and keeps the `### Round <N>` Log entry for each round it runs | (a) one test per row of ADR 9's route table: `job next` prints the expected stage and agents, and `advance` to any other target is refused<br>(b) a round 2 with only `[build]` findings goes build → gate without prose; a round 2 with only `[prose]` findings goes review → prose with no builder<br>(c) `grep -n "is not a builder failure" .claude/skills/factory/SKILL.md` prints nothing<br>(d) `bash factory/checks.sh` passes | | todo |
| 5 | One checks run per commit | (a) **record**: `factory/bin/gate --hook` records the exit code and log of its `checks.sh` run against a key made of HEAD's sha and a hash of the main checkout's `factory/checks.sh` and `factory/config.json`, only when the worktree is clean. It runs and records on every stop, including one with `stop_hook_active` set, where it still lets the stop through<br>(b) **reuse**: `factory/bin/gate` reuses a recorded PASS for the same key and still runs the protected-path and leak checks. `checks.md` says the run was reused and from which sha. A key with no record runs `checks.sh`<br>(c) **builder**: `.claude/agents/builder.md` runs only the tests it touches and leaves the full run to the stop hook. The READY-while-checks-fail exception and the Stop-hook reply rule go<br>(d) **prose-writer**: `.claude/agents/prose-writer.md` never runs `checks.sh`, and commits only when something must change<br>(e) **foreground**: no agent hands back while a command it started is still running | (a) a test: the hook passes on sha X, then `gate` on X writes `GATE: PASS` without running `checks.sh` (a fake `checks.sh` that counts its runs is run once)<br>(b) a test: `gate` on a sha with no record runs `checks.sh`; a recorded FAIL is never reused<br>(c) a test: a dirty tree records nothing<br>(d) a test: a record made before `factory/checks.sh` on main changed is not reused<br>(e) a test: a second stop with `stop_hook_active` set records its run for the new sha<br>(f) `grep -n "checks.sh" .claude/agents/prose-writer.md` prints no instruction to run it<br>(g) `bash factory/checks.sh` passes | | todo |
| 6 | Gate fix passes | (a) **route**: a gate FAIL goes to prose when every file changed since `round_head` (the commit the last green gate passed, or the base in round 1) is in `owners.prose`, and to build otherwise, inside the same round: no `next_round`, a new `gate → prose` transition<br>(b) **cap**: `job.json` counts `fix_passes` in the round, reset by `next_round`. Past `max_fix_passes` (read from `factory/config.json`), `gate` goes to needs-human<br>(c) **no empty pass**: in a fix pass, `advance prose → gate` and `build → gate` refuse when HEAD is still the commit the failed gate checked<br>(d) **rule goes**: step 34a's gate-failure rule (`mentions_path` over the last round's `checks.md` and `checks.log`, and its `brief-add` requirement) and its tests go<br>(e) **prompts**: builder.md and SKILL.md describe the fix pass. `.claude/agents/prose-writer.md` treats a fix pass as prose work: it reads the round's `checks.md` and `checks.log`, fixes the failure inside `prose.files`, and runs the failing test before it hands back | (a) tests: a gate FAIL after a prose-only commit routes to prose, after a code commit to build, and neither changes `round`<br>(b) a test: the fix pass past `max_fix_passes` routes to needs-human<br>(c) a test: a fix pass with no new commit is refused at `→ gate`<br>(d) `grep -n "mentions_path" factory/bin/job` prints nothing<br>(e) `bash factory/checks.sh` passes | | todo |
| 7 | Fewer reviewers | (a) **pick**: `job next` names every routed reviewer in round 1 and in any round where a file outside `owners.prose` changed since the last round's head. In a round where only prose files changed, it names `spec` plus each reviewer whose last-round verdict was `VERDICT: CHANGES`, whatever its finding tags, so an unfixed `[build]` finding is always re-checked<br>(b) **reviews**: `advance gate → review` sets `job.reviews` to those reviewers only, and `check_reviews_done`, `missing_reviews` and `malformed_reviews` read that set<br>(c) **orchestrator**: SKILL.md spawns the reviewers `job next` prints | (a) tests: a prose-only round 2 lists `spec` and the reviewers that said CHANGES; a round 2 that changed code lists every routed reviewer<br>(b) a test: a reviewer with a `[build]` finding is named in round 2 even when the builder committed no code<br>(c) a test: `advance review → approve` passes with only the picked reviews present<br>(d) `bash factory/checks.sh` passes | | todo |
| 8 | Stale claims | (a) **rule**: `.claude/agents/prose-writer.md` (brief mode) reads every file in `prose.files` for claims the branch diff makes false, fixes them even when the brief doesn't name them, and lists each under `## Changes` in `prose.md`. `factory/conventions.md` Public prose states the rule<br>(b) **changelog**: the step's Docs brief asks the prose-writer to make `CHANGELOG.md`'s `## Unreleased` describe only what ships: the #243 entry no longer describes the `## Docs brief addendum` as current behaviour | (a) `grep -n "makes false" .claude/agents/prose-writer.md` prints the stale-claim rule, and it says the fix applies even when the brief doesn't name the claim<br>(b) in `CHANGELOG.md`'s `## Unreleased` section, "addendum" appears only in Upgrading lines about jobs from before step 34a<br>(c) `bash factory/checks.sh` passes | | todo |
| 9 | Smoke runs | (a) **build only**: an issue that changes only a file under `smoke/` with no prose files: the job reaches `approved` or `merged` and the prose-writer is never spawned<br>(b) **prose, clean**: an issue that changes a `smoke/` file and a `smoke/` prose file: round 1 runs builder, prose-writer, gate and every routed reviewer, and the job is approved in round 1 or 2<br>(c) **prose feedback**: on job (b) or a third issue, owner feedback about the prose only: the next round's builder passes it with `brief-add` and changes no code, the prose-writer runs, and `job next` names `spec` and only the reviewers that said CHANGES<br>(d) **record**: the DEVLOG gets one entry with each run's job id, rounds, fix passes, agents spawned, `checks.sh` runs and cost | (a) three jobs reached `approved` or `merged` with no orchestrator workaround<br>(b) the DEVLOG entry lists, for each run, the agents spawned per round, matching ADR 9's route table | | todo |

## Needs the owner

- **Before step 6 is queued:** add `max_fix_passes` to `factory/config.json` (a protected path). The
  builder adds it to `templates/config.json` and its README row.
- **Before step 9:** add a `smoke/` prose path to `prose_paths` in `factory/config.json`, so the
  smoke issues have a prose file that isn't public prose.
- **Step 9:** file and run the three smoke issues, and send the feedback in (c). It is filed with
  `--no-factory`.
- **Each step:** run it with no other job in flight, and merge it.

## Docs to update

| Step | Doc | Change |
|---|---|---|
| 1 | `GLOSSARY.md` | The Prose-writer entry drops the sentence about jobs without `owners`. |
| 2 | `GLOSSARY.md` | A Spec check entry; the Criterion tag entry says `advance spec → build` refuses a bad tag. |
| 3 | `GLOSSARY.md` | A Finding tag entry. |
| 4 | `GLOSSARY.md`, `README.md` | A Next entry; the Prose-writer entry says it runs only with prose work; README's pipeline text names `job next`. |
| 5 | `README.md`, `CHANGELOG.md` | The gate reuses the stop hook's run for the same commit. |
| 6 | `GLOSSARY.md`, `CHANGELOG.md`, `templates/README.md` | A Fix pass entry; the Brief-add entry drops the gate-failure sentence; the `max_fix_passes` key. |
| 7 | `CHANGELOG.md` | Later rounds run fewer reviewers. |
| 8 | `CHANGELOG.md` | The stale-claim rule; the #243 entry reworded. |

Each step's spec puts its rows in `## Files` and the Docs brief, so its prose-writer writes them.
Every step adds its `CHANGELOG.md` Unreleased line.

## Open

- **Claim-preservation check:** a mechanical check that the prose-writer changed no claim it didn't
  list. Left out of this epic.
- **Owner feedback routed by tag:** feedback could carry `[build]` and `[prose]` tags like a review,
  so prose-only feedback skips the builder. Today it goes to the builder, who passes it with
  `brief-add`.
- **A deterministic smoke for a `[prose]` finding:** step 9 can't force a reviewer to raise one, so
  the prose-only round with no builder is covered by step 4's tests, not a live run.
