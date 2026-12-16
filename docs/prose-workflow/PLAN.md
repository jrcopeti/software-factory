# Prose workflow: each round runs only the work it has

**Goal:** a factory round runs only the agents that have work. One script decides which, from
facts it can read (criterion and finding tags, `owners`, `brief_add`, the gate result, the files
changed, the recorded `checks.sh` runs). The orchestrator does what that script prints. The spec is
checked before build, the reviewers tag their findings, `checks.sh` runs once per commit, and a gate
failure costs a fix pass, not a round. This fixes what jobs 072 (step 34, #243) and 073 (step 34a,
#245) showed.

**Done when:** steps 1 to 8 are merged and the three smoke runs in step 9 pass: each reaches
`approved` or `merged`, and its `events.jsonl` matches ADR 9's route table.

## Decisions

- **Each round runs only the work it has** ([ADR 9](../adr/0009-each-round-runs-only-the-work-it-has.md)).
  The ADR has the workflow diagram, the route table and the `checks.sh` budget.
- **`job next <id>` is the only route, for every stage.** It prints the stage, what to run (agents,
  or a script such as `factory/bin/gate`) and the prompt line to send. `advance <id>` with no
  target takes what `next` picked, and `resolve-check` uses the same route function. Only these
  moves are made outside it, by the owner's commands or the orchestrator's retry rule: `→ merged`,
  `→ rejected` (`job reject`), `→ build` from needs-human or approved (`job feedback`),
  `approved → needs-human` (a closed PR or a reason), `needs-info → intake` (`job queue`, on the
  author's reply), and `review → needs-human` for a review still missing or malformed after one resume and one respawn.
  ADR 9 has the same list.
- **Tags, never guesses.** Criteria carry `[build]` or `[prose]` (step 34a), and so does every
  review finding. Nothing is routed from a path found in free text, so step 34a's `mentions_path`
  gate-failure rule goes.
- **Prose work means the prose-writer's inputs changed since it last ran.** It is any one of:
  (A) in a job with prose files, the prose-writer has never run (round 1, or a later round when a
  blocked build kept it from running), or a review in any round since its last run has a `[prose]`
  finding; (B) `brief_add` has an entry the prose-writer wasn't given when it last ran; (C) a gate
  failure is pinned on prose, even when the prose-writer already ran in this round. This replaces
  34a's "every round", and a builder fix pass never respawns an idle prose-writer. When it is
  skipped, the last `prose.md` ticks stand, and the spec reviewer re-checks every `[prose]` criterion
  each round, along with any claim in `owners.prose` files that the round's diff makes false.
- **No jobs from before step 34 run again,** so the path for jobs without `owners` and the "a spec
  with no tagged criteria passes" allowance go.
- **The spec check is mechanical:** exact tags, a `Verify:` clause on every criterion, `[prose]`
  criteria only with prose files and at least one with them, and `## Files` agreeing with the Docs
  brief. No judgement agent. A refusal resumes the spec-writer once, as today.
- **One full `checks.sh` per commit:** the builder's stop hook runs it and records the result, the
  gate reuses a PASS for the same key, and the prose-writer never runs it.
- **A gate failure is a fix pass inside the round,** up to `max_fix_passes`. It is pinned on the
  files changed since the last commit with a recorded PASS under the current key: only prose files goes to the
  prose-writer, anything else or nothing goes to the builder. Rounds count review rounds only.
- **Every transition and every `checks.sh` run is logged** to `factory/jobs/<id>/events.jsonl`, so a
  run can be checked against the route table without trusting an agent's account.
- **The prose-writer fixes stale claims:** a claim in its `prose.files` that the branch makes false
  is fixed, even when the brief doesn't name it.
- **Each step runs alone,** with no other job in flight: every step but 9 changes `factory/bin/job`
  or an agent prompt, and the running factory is main's code. Step 4a lands before 4b so the
  orchestrator that builds 4b already has a tested route function.
- **Steps 33 and 33a are not part of this epic.**

## Steps

| # | Step | Description | Done when | Not done | Status |
|---|---|---|---|---|---|
| 1 | Legacy out | (a) **code**: remove the path for jobs without `owners` from `factory/bin/job`: `docs_brief_files`, the build.md `## Docs brief` branch in `advance build → gate` and `build → prose`, `check_path`'s `spaces` mode, and `cmd_brief_add`'s refusal that points a job without `owners` to build.md's `## Docs brief`. `advance` from `build`, `prose`, `gate` or `review` refuses a `job.json` with no `owners` key, saying the job was specced before step 34 and must be rejected and filed again<br>(b) **prompts**: remove every sentence about jobs without `owners` from `.claude/agents/builder.md`, `.claude/agents/prose-writer.md`, `.claude/skills/factory/SKILL.md` and `factory/conventions.md`<br>(c) **tests**: delete the tests for the old path in `tests/test_prose.py`, and give every fixture in `tests/test_prose.py` and `tests/test_resolve.py` an `owners` key | (a) `grep -n -e docs_brief_files -e spaces= factory/bin/job` prints nothing<br>(b) `grep -n "build.md's .## Docs brief" factory/bin/job` prints nothing<br>(c) a test drives `job advance <id> gate` on a `job.json` without `owners` and gets a refusal naming step 34, with `job.json` unchanged<br>(d) `grep -rn -i -E -e "without .?owners" -e "no .?owners.? key" .claude factory/conventions.md` prints nothing<br>(e) `bash factory/checks.sh` passes | | done 2026-12-14 (#258) |
| 2 | Spec check | (a) **tags**: `advance spec → build` refuses a numbered item under `## Acceptance criteria` that doesn't start with exactly `[build]` or `[prose]`, naming the item number and the tag it found (or none). The allowance for a spec with no tagged criteria goes<br>(b) **owners**: it refuses a `[prose]` criterion when `owners.prose` is empty (retag it `[build]` or add the file to `## Files` and the Docs brief), and a job whose `owners.prose` is non-empty with no `[prose]` criterion<br>(c) **verify**: it refuses a criterion with no `Verify:` clause, naming its number<br>(d) **atomic**: a refused spec saves nothing to `job.json`<br>(e) **prompt**: `.claude/agents/spec-writer.md` states the tag, `Verify:` and owner rules in the criterion format | (a) one test per refusal through the `job` CLI: a missing tag, `[Prose]`, `[docs]`, `[prose]` with empty `owners.prose`, prose files with no `[prose]` criterion, a criterion with no `Verify:`; each names the item and leaves `job.json` bytes unchanged<br>(b) a spec meeting every rule advances to `build`<br>(c) `grep -n "Verify:" .claude/agents/spec-writer.md` prints the format line<br>(d) `bash factory/checks.sh` passes | | done 2026-12-15 (#260) |
| 3 | Tagged findings | (a) **contract**: every reviewer prompt (`reviewer-code`, `reviewer-spec`, `reviewer-adversarial`, `reviewer-security`, `reviewer-ui`, `reviewer-ux`) writes each finding as a numbered line starting with `[build]` or `[prose]` (`[prose]` only when the fix lies only in files in `owners.prose`, which the reviewer reads from `job.json`), under `## Findings`, or `## Caused by this change` for the adversarial reviewer<br>(b) **malformed**: `job` counts a `VERDICT: CHANGES` review as malformed when it has no tagged finding, a finding whose tag isn't exactly `[build]` or `[prose]`, or a `[prose]` finding that names no file in `owners.prose`. It takes the existing malformed-review path (resume, respawn, then needs-human)<br>(c) **ticks and claims**: `reviewer-spec` re-checks every `[prose]` criterion against the branch each round, and reads the files in `owners.prose` for claims the round's diff makes false, even in a round where the prose-writer didn't run. It files a `[prose]` finding for each | (a) tests through the `job` CLI: a CHANGES review with an untagged finding, with `[docs]`, with a `[prose]` finding naming no `owners.prose` file, and with no findings is malformed; one with valid tagged findings is not; a PASS review with no findings is not<br>(b) `grep -c "\[build\]" .claude/agents/reviewer-*.md` prints at least 1 for each reviewer<br>(c) `bash factory/checks.sh` passes | | done 2026-12-14 (#259) |
| 4a | job next, read-only | (a) **command**: new `factory/bin/job next <id>` prints three lines and changes nothing: `stage: <stage>`, `run: <agents or script>` (for example `builder`, `prose-writer`, `factory/bin/gate <id>`, `job resolve-check <id>`, or every routed reviewer) and `prompt: <line to send>` (new round, fix pass, prose round, resume). It covers every non-terminal stage, including `STATUS: BLOCKED` and the round limit going to needs-human. Listed in `--help`<br>(b) **route function**: one function in `factory/bin/job` holds the routing that `advance`'s refusals and SKILL.md's stage rules hold today (SKILL.md's sections for intake, spec, build, prose, gate, review, approve and approved), with today's rules unchanged. `next` prints its result<br>(c) **parity**: a test walks every fixture state in `tests/test_prose.py`, `tests/test_job.py` and `tests/test_resolve.py` and checks that the target `next` names is one `advance` accepts today, and that each other non-exempt target is refused | (a) the parity test passes for every fixture state<br>(b) a test per stage: `next` prints the expected `stage`, `run` and `prompt` lines, and `job.json` bytes are unchanged after it<br>(c) `job --help` lists `next <id>`<br>(d) `bash factory/checks.sh` passes | | done 2026-12-15 (#261) |
| 4b | Route by job next | (a) **advance**: `advance <id>` with no target takes the transition the route function picks; `advance <id> <target>` is refused for any target it didn't pick, naming what `next` prints. Only the exempt moves in this plan's Decisions are made outside it. `cmd_resolve_check` uses the route function instead of choosing its own target. Each build, prose and spec check is written once: `advance` and the route function call the same check, and the copies 4a added (`check_build_ready`, `check_prose_ready`, `check_spec_ready`) or `advance`'s inline versions go. The owner unblocks a job only with `job feedback`: `advance needs-human build` is refused unless a feedback file is newer than the job's last move into needs-human in `events.jsonl`, whatever sent it there (a BLOCKED builder or prose-writer, the round limit, an escalation, a malformed review), so no unblock goes unrecorded<br>(b) **ADR 9 rules**: the route function follows ADR 9's table: prose runs only with prose work as this plan's Decisions defines it; after review CHANGES, build when there is a `[build]` finding or owner feedback, prose when there are only `[prose]` findings (a new `review → prose` transition that calls `next_round`, `start_prose` and `write_brief_add`), approve when every review passed; at the round limit, needs-human whatever the tags; a BLOCKED prose-writer goes to needs-human<br>(c) **prose-writer input**: in a prose round after review, `.claude/agents/prose-writer.md` reads the `[prose]` findings in round N-1's reviews, and keeps a `### Round <N>` Log entry for each round it runs<br>(d) **events**: every transition appends `{"at", "kind": "advance", "from", "to", "round"}` to `factory/jobs/<id>/events.jsonl`<br>(e) **orchestrator**: `.claude/skills/factory/SKILL.md` runs `job next` after each agent or script returns and does what it prints; its per-stage routing rules and the text about reading a refusal that names the other target go. `job next` keeps carrying the rules SKILL.md loses: the small-conflict resume order (a dirty or mid-merge worktree goes to the owner, an untouched HEAD respawns the conflict-resolver, a new commit runs `resolve-check`) and an unpushed resolver merge at the gate, reported and stopped<br>(f) **tests**: `ParityMixin` and its guard test go from `tests/harness.py` and the test classes that use it, since `advance` itself refuses any target `next` didn't pick | (a) one test per row of ADR 9's route table: `next` prints the expected stage and agents, `advance <id>` takes it, and `advance` to any other non-exempt target is refused with a message naming what `next` prints<br>(b) a round 2 with only `[build]` findings goes build → gate without prose; a round 2 with only `[prose]` findings goes review → prose with no builder, and `brief-add.md` exists<br>(c) a builder fix pass in a round where prose already ran doesn't route to prose<br>(d) each transition in those tests appears in `events.jsonl`<br>(e) `grep -n "is not a builder failure" .claude/skills/factory/SKILL.md` prints nothing<br>(f) tests: `next` prints the expected lines for each small-conflict resume case and for an unpushed resolver merge at the gate<br>(g) tests: a job blocked at build, and one at the round limit, each with only feedback older than its move into needs-human, is refused `advance needs-human build` with `job.json` unchanged; after `job feedback`, `next` names the builder with the feedback prompt<br>(h) `grep -rn ParityMixin tests` prints nothing, and `advance` holds no inline copy of a check the route function calls<br>(i) `bash factory/checks.sh` passes | | done 2026-12-15 (#263) |
| 5 | One checks run per commit | (a) **record**: `factory/bin/gate --hook` appends each `checks.sh` run to `events.jsonl` as `{"kind": "checks", "sha", "key", "exit", "source": "hook"}`, where `key` hashes the main checkout's `factory/checks.sh` and the `factory/config.json` keys `checks.sh` reads, and only when the worktree is clean. It runs and records on every stop, including one with `stop_hook_active` set, where it still lets the stop through<br>(b) **reuse**: `factory/bin/gate` reuses a recorded PASS for the same sha and key and still runs the protected-path and leak checks. `checks.md` says the run was reused and from which sha. With no matching PASS it runs `checks.sh` and records it with `"source": "gate"`<br>(c) **builder**: `.claude/agents/builder.md` runs only the tests it touches and leaves the full run to the stop hook. The READY-while-checks-fail exception and the Stop-hook reply rule go<br>(d) **prose-writer**: `.claude/agents/prose-writer.md` never runs the full `checks.sh`, and commits only when something must change<br>(e) **foreground**: no agent hands back while a command it started is still running | (a) a test: the hook passes on sha X, then `gate` on X writes `GATE: PASS` without running `checks.sh` (a fake `checks.sh` that counts its runs is run once)<br>(b) a test: `gate` on a sha with no record runs `checks.sh`; a recorded FAIL is never reused<br>(c) a test: a dirty tree records nothing<br>(d) a test: a record made before `factory/checks.sh` on main changed is not reused, and one made before an edit to an unrelated config key is<br>(e) a test: a second stop with `stop_hook_active` set records its run for the new sha<br>(f) `grep -n "checks.sh" .claude/agents/prose-writer.md` prints no instruction to run the full suite<br>(g) `bash factory/checks.sh` passes | | done 2026-12-15 (#264) |
| 6 | Gate fix passes | (a) **pin**: a gate FAIL is pinned on the files changed between the last commit with a recorded `checks.sh` PASS under the current key in `events.jsonl` (or the base, when none) and the failed commit. Only files in `owners.prose` goes to prose; anything else, or no change at all, goes to build<br>(b) **in the round**: the fix pass stays in the round (no `next_round`, a new `gate → prose` transition) and records `fix: {"head": <failed sha>, "passes": n}` in `job.json`, reset by `next_round`. Past `max_fix_passes` (read from `factory/config.json`) the route is needs-human<br>(c) **builder's prose check**: during a fix pass, `advance build → …` checks for prose edits only in `fix.head..HEAD`, so the prose-writer's earlier commits in the round don't refuse the builder<br>(d) **re-run**: `→ gate` with HEAD still at `fix.head` is allowed once per round, for a flaky failure, and refused after that<br>(e) **rule goes**: step 34a's gate-failure rule (`mentions_path` over the last round's `checks.md` and `checks.log`, and its `brief-add` requirement) and its tests go<br>(f) **prompts**: builder.md and SKILL.md describe the fix pass. `.claude/agents/prose-writer.md` treats a prose fix pass as prose work: it reads the round's `checks.md` and `checks.log`, fixes the failure inside `prose.files`, and runs the failing test before it hands back | (a) tests: a FAIL after a prose commit whose parent has a recorded PASS routes to prose; after a code commit to build; with no change since the last PASS (a small-conflict merge) to build; a PASS recorded under an older key is not used for the pin; none changes `round`<br>(b) a test: round 1 builder → prose → gate FAIL on a code test → builder fix pass is not refused for the prose-writer's commits<br>(c) a test: past `max_fix_passes` the route is needs-human<br>(d) a test: one re-run with no new commit is allowed, a second is refused<br>(e) `grep -n "mentions_path" factory/bin/job` prints nothing<br>(f) `bash factory/checks.sh` passes | | done 2026-12-16 (#266) |
| 6a | Feedback sets the old decision aside | `job feedback` moves a `needs-human` or `approved` job back to build (`factory/bin/job`, the `old in {"needs-human", "approved"}` branch of `advance`), but it leaves the old `decision.md` in place. The `approved → gate\|prose` branch renames it to `decision-<round>.md` so the approver writes a new one; the feedback branch doesn't.<br>When that job reaches `approve` again, `job next` reads the stale first line: a stale `ESCALATE` makes it pick `needs-human` with `run: none`, so the approver never runs and `advance` posts the old decision on the PR; a stale `APPROVE` makes it pick `approved` without a new approval.<br>Seen on job 080 (#253, PR #266): round 3 escalated, the owner sent feedback, rounds 4–6 passed review, and `job next` in `approve` skipped the approver. The stale file was renamed to `decision-3.md` by hand to get past it.<br>Fix: in the feedback branch, rename `decision.md` to `decision-<round>.md`, as the `approved → gate\|prose` branch does, but only after the move's git, gh and save steps succeed. | (a) a test: a needs-human job with an ESCALATE `decision.md`, sent back with `job feedback`, has `decision-<N>.md` and no `decision.md` after `advance … build`; after its next review round passes, `job next` in `approve` names the approver<br>(b) the same for an `approved` job with an APPROVE `decision.md`: `job next` in `approve` names the approver instead of picking `approved`<br>(c) `bash factory/checks.sh` passes | | done 2026-12-16 (#268) |
| 7 | Fewer reviewers | (a) **pick**: the route function names every routed reviewer in round 1 and in any round where a file outside `owners.prose` changed since the last round's head, leaving out files a merge from the base brought in (as `round_prose_files` does). In a round where only prose files changed, it names `spec` plus each reviewer whose last-round verdict was `VERDICT: CHANGES`, whatever its finding tags, so an unfixed `[build]` finding is always re-checked<br>(b) **reviews**: `advance gate → review` sets `job.reviews` to those reviewers only, and `check_reviews_done`, `missing_reviews` and `malformed_reviews` read that set | (a) tests: a prose-only round 2 lists `spec` and the reviewers that said CHANGES; a round 2 that changed code lists every routed reviewer; a round whose only non-prose changes came from a base merge counts as prose-only<br>(b) a test: a reviewer with a `[build]` finding is named in round 2 even when the builder committed no code<br>(c) a test: `advance review → approve` passes with only the picked reviews present<br>(d) `bash factory/checks.sh` passes | | done 2026-12-16 (#269) |
| 8 | Stale claims | (a) **rule**: `.claude/agents/prose-writer.md` (brief mode) reads every file in `prose.files` for claims the branch diff makes false, fixes them even when the brief doesn't name them, and lists each under `## Changes` in `prose.md`. `factory/conventions.md` Public prose states the rule<br>(b) **changelog**: the step's Docs brief asks the prose-writer to make `CHANGELOG.md`'s `## Unreleased` describe only what ships: the #243 entry no longer describes the `## Docs brief addendum` as current behaviour | (a) `grep -n "makes false" .claude/agents/prose-writer.md` prints the stale-claim rule, and it says the fix applies even when the brief doesn't name the claim<br>(b) in `CHANGELOG.md`'s `## Unreleased` section, "addendum" appears only in Upgrading lines about jobs from before step 34a<br>(c) `bash factory/checks.sh` passes | | done 2026-12-16 (#270) |
| 9 | Smoke runs | (a) **build only**: an issue that changes only a file under `smoke/` with no prose files: the job reaches `approved` or `merged` and the prose-writer is never spawned<br>(b) **prose, clean**: an issue that changes a `smoke/` file and a `smoke/` prose file: round 1 runs builder, prose-writer, gate and every routed reviewer, and the job is approved in round 1 or 2<br>(c) **prose feedback**: a third issue like (b), with `auto_merge` unable to merge it before feedback (the owner sends feedback while it is in `needs-human` or `approved` and unmerged): feedback about the prose only, the next round's builder passes it with `brief-add` and changes no code, the prose-writer runs, and `next` names `spec` and only the reviewers that said CHANGES<br>(d) **record**: the DEVLOG gets one entry with each run's job id, rounds, fix passes, agents spawned, `checks.sh` runs and cost, taken from `events.jsonl` | (a) three jobs reached `approved` or `merged`<br>(b) for each run, every `advance` event out of `build`, `prose`, `gate` or `review` in `events.jsonl` matches a row of ADR 9's route table, and no `checks.sh` run repeats a sha and key that already passed | | todo |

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
| 4a | `GLOSSARY.md` | A Next entry. |
| 4b | `GLOSSARY.md`, `README.md`, `CHANGELOG.md` | The Prose-writer entry says it runs only with prose work, and the Next entry still matches what `next` does once `advance` takes its pick; README's pipeline text names `job next` and `events.jsonl`. |
| 5 | `README.md`, `CHANGELOG.md` | The gate reuses the stop hook's run for the same commit. |
| 6 | `GLOSSARY.md`, `CHANGELOG.md`, `templates/README.md` | A Fix pass entry; the Brief-add entry drops the gate-failure sentence; the `max_fix_passes` key. |
| 7 | `CHANGELOG.md` | Later rounds run fewer reviewers. |
| 8 | `CHANGELOG.md` | The stale-claim rule; the #243 entry reworded. |

Each step's spec puts its rows in `## Files`. Rows for files in `prose_paths` also get a Docs brief
heading, and the prose-writer writes them; the builder writes the rest.
Every step adds its `CHANGELOG.md` Unreleased line. If the CHANGELOG has moved by the time a step
is specced, the step's spec names the file where it lives then.

## Open

- **Claim-preservation check:** a mechanical check that the prose-writer changed no claim it didn't
  list. Left out of this epic.
- **Owner feedback routed by tag:** feedback could carry `[build]` and `[prose]` tags like a review,
  so prose-only feedback skips the builder. Today it goes to the builder, who passes it with
  `brief-add`.
- **A deterministic smoke for a `[prose]` finding:** step 9 can't force a reviewer to raise one, so
  the prose-only round with no builder is covered by step 4b's tests, not a live run.
- **Two `gh pr list` calls per move:** each `job advance` looks up the PR twice. One lookup per
  move would do. Found in step 4b's review (#263).
- **The in-memory `_moves` queue:** `advance` queues each move in a module-level list and `save`
  writes it to `events.jsonl`. A move that is never saved stays queued in that process. Found in
  step 4b's review (#263).
- **An event without its move:** `save` appends the event before it writes `job.json`, so if the
  `job.json` write fails, `events.jsonl` records a move the job never made. The other order lost
  the event instead. Found in step 4b's review (#263).
- **"Gated but not pushed" recovery:** SKILL.md's small-conflict `gate` bullet, `job next`'s
  "report it and stop" line and `resolve-check`, which reruns the gate and pushes from `gate`,
  describe the recovery of an unpushed resolver merge slightly differently. Found in step 4b's
  review (#263).
- **A retry prompt on the first spawn:** right after `job advance` moves a job into `spec` or
  `review`, `job next` prints a retry prompt as if an agent had already run: "spec.md doesn't
  exist" for the spec-writer, and "Write round-N/review-<r>.md now." for each reviewer. Before the
  move it prints the usual `<header>` line. `job next` can't tell "no agent has run yet" from "the
  agent ran and wrote nothing", so the orchestrator has to send the usual header on a first spawn.
  Found in step 5's run (#264).
- **A forged checks record:** `factory/bin/gate` skips `checks.sh` when `events.jsonl` holds a
  `kind: "checks"` PASS for the same sha and key, and any agent with Bash can append such a line to
  its job's file. An agent that sets PATH or the environment for its own stop hook can also get an
  honest-looking PASS. The builder already controls the worktree, and CI still runs `checks.sh` on
  the PR, so a forged line can't merge a red branch unseen, but the factory gate's PASS then proves
  less than it says. A fix could keep the records out of the agents' reach, or sign them. Found in
  step 5's review (#264).
- **A forged `source` in the gate's report:** the gate writes a reused record's `source` into
  `checks.md`, `checks.log` and its `GATE:` line without checking it. A JSON string can hold `\n`,
  so a forged line can add a fake section, such as `## Protected paths` "None changed.", that the
  reviewers and the approver read. `job`'s header parsing stops at the first blank line, so the
  `GATE:` and `COMMIT:` values can't be faked. Accepting only `"hook"` or `"gate"` and treating
  anything else as no match would close it. Found in an extra security review of step 5 (#264).
- **A clean tree that hides changes:** the hook and the gate record a run when
  `git status --porcelain --untracked-files=all` prints nothing, but status stays empty for a file
  marked `--skip-worktree` or `--assume-unchanged` and then edited, for paths a sparse checkout
  leaves off disk, for files excluded through `.git/info/exclude` or `.gitignore`, and when
  `core.fsmonitor` reports no change. So a recorded PASS can come from a run that didn't test the
  commit. The gate had the same blind spot before step 5, but the record now stands in for a
  later run. A fix could refuse to record when `git ls-files -v` shows those flags or sparse
  checkout is on, or run the checks in a fresh `git worktree add --detach <sha>`. Found in an
  extra security review of step 5 (#264).
- **A builder process still running during the hook's run:** the hook's `checks.sh` run happens
  while the builder's session is alive, and the tree is compared only before and after the run.
  A process the builder left in the background (a test run, a file watcher) can change a tracked
  file mid-run and restore it, and the PASS still counts. Today only the agents' "still running"
  rule guards it. Found in an extra security review of step 5 (#264).
- **A `gh` outage costs a fix pass:** when the PR body can't be read, the gate's leak check reports
  it as a finding, so the gate FAILs and the failure starts a fix pass. This predates step 6. It needs
  a decision on how infrastructure errors fit the gate's verdicts. Found in an extra review of step 6
  (#266).
- **SHA-256 support:** GitHub's SHA-256 repositories are in public preview since 2026-12-03. The
  pin's 40-hex check in `job` and `preflight`'s object-format check are the places to change. Found
  in an extra review of step 6 (#266).
- **The `approved → gate|prose` branch loses `decision.md` on a failed move:** that branch of
  `advance` renames `decision.md` to `decision-<round>.md` before its git and gh calls, so when one
  of them fails, the job stays `approved` with no `decision.md` and every retry of `resolve-check`
  crashes. It predates step 6a, which fixed the same order in the feedback branch. Found in #267's
  review.
- **A stale `decision.md` after a saved feedback move:** step 6a's `save` writes `job.json` and
  then renames `decision.md`. If the process dies between the two, or the rename fails (only seen
  with a directory at `decision-<N>.md`), the job is in `build` with the old decision. At `approve`
  a stale `ESCALATE` skips the approver, and a stale `APPROVE` moves the job to `approved` without
  a new approval, which `job merge` can then merge. A fix could set aside any `decision.md` on the
  move into `approve`, since the approver hasn't run yet there; that would also cover jobs parked
  before step 6a. Found in #267's review.
- **Step 6's re-run wording:** row 6 (d) says a re-run of `fix.head` is allowed once per round. As
  built, each agent (the builder and the prose-writer) gets one re-run per round, since a single
  shared re-run either refused the agent that never used it or let one agent re-run without limit.
  ADR 9's gate budget is updated to `max_fix_passes + 3` per round. The row is left as written for
  the owner to reword. Found in step 6's review (#266).
- **Step 7's both-sides base merge:** when the base and the branch both changed a file and the
  builder's merge of the base keeps the base's version, the branch's reviewed change is dropped,
  and `not_from_base` counts the file as merged in. If nothing else in the round is outside
  `owners.prose`, only `spec` reviews it. Step 7's spec allows this: a file that equals the version
  a merge in the round brought in from a commit already on the base isn't a change of the round. A
  fix could count a merged file as the branch's whenever the merge result differs from the branch
  side. Found in step 7's round 5 review (#269).
- **The dashboard's reviewer chips after step 7:** `factory/dashboard.html` draws a chip for every
  routed reviewer (`job.agents.reviewers`), not for the round's picked set (`job.reviews`). In a
  round that runs fewer reviewers, the ones not picked show as pending, and the round never shows
  as settled. It is a UI change, left for a later step. Found in #269's review.
