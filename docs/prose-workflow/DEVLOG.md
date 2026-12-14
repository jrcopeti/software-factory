# Prose workflow: devlog

## 2026-12-14: Prose workflow planned (steps 1 to 9)

Jobs 072 (step 34, #243) and 073 (step 34a, #245) built prose ownership, and both showed how the
round around it wastes work and breaks. 072 took six rounds, four of them on edge cases in parsing
the builder's markdown addendum. 073 took three, two of them on line breaks in `brief-add`
arguments, and every adversarial review raised the same open case: a `[prose]` criterion in a job
with no prose files is ticked by no one. The owner merged #245 without its round-4 brief, so its
three items (spec-time tag checks, no `checks.sh` from a prose-writer that made no commit, the
CHANGELOG contradiction) are still open. Both jobs are in the extraction DEVLOG
(`docs/extraction/DEVLOG.md`, 2026-12-14 entries).

Reading both jobs and `factory/bin/job` found more. `checks.sh` ran up to four times a round
(builder, its stop hook, prose-writer, gate), about 5.5 minutes each. The orchestrator learnt the
route by trying `advance` and reading the refusal. A gate failure caused by prose took two agents
to fix and used up a review round, and so did any other gate failure. The prose-writer ran every
round even with nothing to do. Every reviewer re-ran on a one-line prose fix. The prose-writer
wrote only what the brief named, so the stale #243 CHANGELOG entry went through.

The grill settled ADR 9: each round runs only the agents with work, `job next` is the one route,
review findings carry `[build]` or `[prose]` tags like criteria, the spec is checked by script
before build (tags, `Verify:`, owners), the stop hook's `checks.sh` run is reused by the gate for
the same sha, a gate failure is a fix pass inside the round, a prose-only round runs fewer
reviewers, and the prose-writer fixes claims the branch makes false. The legacy path for jobs
without `owners` goes, since none will run again. The owner chose three live smoke runs as the
proof, not steps 33 and 33a, which stay out of this epic. Glossary terms (Spec check, Finding tag,
Next, Fix pass) land with the steps that build them, through each step's prose-writer, since
`GLOSSARY.md` is a prose file.

A codebase-design review of the plan found that a fix pass would refuse the builder for the
prose-writer's earlier commits, blamed failures by `round_head` (so round-1 prose failures and
base-merge failures went to the wrong agent), respawned an idle prose-writer on every builder fix
pass, and left the owner's and the retry rule's moves with no route. So `job next` now covers every
stage and `advance <id>` takes what it picked, prose work means the writer's inputs changed since
it ran, a failure is pinned on the files changed since the last recorded PASS, and every transition
and `checks.sh` run goes to `events.jsonl`, which step 9 checks against the route table. Step 4
split into 4a (a read-only `next` with a parity test against today's `advance`) and 4b (the
switch-over), since the merged step 4 is the orchestrator that builds step 5.

## 2026-12-14: step 1 built (#258)

Step 1 (Legacy out) removes the path for jobs without `owners` from `factory/bin/job`:
`docs_brief_files`, `check_path`'s spaces mode, and the build.md `## Docs brief` route in
`advance build → gate|prose`, which now always goes through `route_owners`. The prose-edit
refusal and `brief-add` no longer point to build.md's Docs brief.

`advance` out of `build`, `prose`, `gate` or `review` now refuses a `job.json` with no `owners`
key, right after the legal-transition check and before any side effect, so `job.json` stays
byte-identical. The message names step 34 and tells the owner to reject the job and file the issue
again; `brief-add` uses the same message. `→ needs-human` and `→ merged` stay open, since `job
reject` works only from a waiting stage, so a legacy job can still reach `needs-human` and be
rejected, and a PR the owner already merged is still recorded.

The builder, prose-writer and factory skill prompts lost their sentences about jobs without
`owners`. In `tests/test_prose.py` the build.md Docs brief tests went, the rest moved to the owners
route, and a new test drives `advance gate` on a job with no `owners`. The fixtures in
`tests/test_resolve.py` and `tests/test_reviews.py` gained an `owners` key. The prose-writer drops
the Glossary's sentence about jobs without `owners`. `bash factory/checks.sh` passed before the
gate.
