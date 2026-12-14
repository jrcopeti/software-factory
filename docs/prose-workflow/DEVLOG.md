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
