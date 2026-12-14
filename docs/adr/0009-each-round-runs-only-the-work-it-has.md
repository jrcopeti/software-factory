# 9. Each round runs only the work it has

Status: accepted, 2026-12-14

Steps 34 and 34a split a job's files between the builder and the prose-writer, but the round
around them stayed fixed. Every round ran the builder, then the prose-writer (34a sent every round
of a job with prose files through prose so its ticks stayed fresh), then the gate, then every
reviewer. `checks.sh` ran up to four times on one round: the builder, the builder's stop hook, the
prose-writer and the gate, each about 5.5 minutes in this repo. The orchestrator learnt where to go
next by trying `advance prose` or `advance gate` and reading the refusal. A gate failure caused by
prose went builder, then `brief-add`, then prose, which is two agents for one fix, and every gate
failure used up a review round. Jobs 072 and 073 showed all of it.

So a round runs only the agents that have work, and one script decides which:

- **`job next <id>` is the only route.** It reads `owners`, the round, the finding tags in the last
  reviews, `brief_add`, the gate result and the files changed, and prints what runs next. `advance`
  uses the same function and refuses any other target. The orchestrator spawns what `job next`
  prints and never probes.
- **Findings are tagged like criteria.** Every review finding starts with `[build]` or `[prose]`.
  An untagged finding makes the review malformed. The route reads tags, never guesses from text.
- **The prose-writer runs only with prose work:** round 1 of a job with prose files, a `[prose]`
  finding, or a `brief-add` fact from this round. When it is skipped, the last `prose.md` ticks
  stand, and the spec reviewer re-checks each `[prose]` criterion every round and files a `[prose]`
  finding for one that no longer holds.
- **The spec is checked before build.** `advance spec → build` refuses a criterion without an exact
  tag or a `Verify:` clause, a `[prose]` criterion in a job with no prose files, and a job with
  prose files and no `[prose]` criterion.
- **One full `checks.sh` per commit.** The builder runs only the tests it touches. Its stop hook runs
  the full suite on every stop and records the result against HEAD's sha plus a hash of the main
  checkout's `checks.sh` and config, on a clean tree. The gate reuses a recorded PASS for the same
  key and still runs the protected-path and leak checks. A builder that fixes a failure after the
  hook's nudge costs one more run. The
  prose-writer never runs `checks.sh`.
- **A gate failure is a fix pass, not a round.** It goes to the prose-writer when only prose files
  changed since `round_head` (the commit the last green gate passed), otherwise to the builder, inside the same round, up to
  `max_fix_passes`. Rounds count only review rounds.
- **Later rounds run fewer reviewers.** Every routed reviewer runs in round 1 and in any round where
  non-prose files changed. A prose-only round runs the spec reviewer and each reviewer that said
  CHANGES last round, so an unfixed `[build]` finding is always checked again.

```
 issue ──▶ intake ──▶ spec-writer ──▶ SPEC CHECK (advance spec → build)
                          ▲            │ exact [build]/[prose] tags
                          │ refused,   │ every criterion has Verify:
                          │ 1 resume   │ [prose] only if prose files
                          └────────────┤ ≥1 [prose] per prose job
                                       │ Files ⇄ Docs brief agree
                                       ▼ ok: owners saved
               ┌──────────── job next <id> ────────────┐
               │ reads: owners, round, finding tags,    │
               │ brief_add, gate result, changed files  │
               └──────┬─────────────┬──────────────┬────┘
                      ▼             ▼              ▼
                  builder      prose-writer    approver
                  (tests it    (no checks.sh)      │
                   touches;         │              ▼
                   stop hook        │          approved /
                   runs all)        │          needs-human
                      └──────┬──────┘
                             ▼
                           gate ──FAIL──▶ fix pass, same round:
                             │             only prose files changed
                             │             since round_head → prose
                             │             else → builder
                             ▼ PASS
                 reviewers chosen by job next,
                 each finding tagged [build] or [prose]:
                 round 1 / non-prose files changed → all
                 prose-only round → spec + any that
                                    said CHANGES last round
                             │
                             ▼
                        job next: all PASS → approver,
                        else the next round's agents
```

What sends a later round to each agent:

```
  work this round                  builder   prose-writer
  ───────────────────────────────  ───────   ────────────
  gate FAIL, non-prose changed        ✓           –
  gate FAIL, only prose changed       –           ✓
  [build] findings only               ✓           –
  [build] + [prose] findings          ✓           ✓
  [prose] findings only               –           ✓
  owner feedback on code              ✓           –
  owner feedback on prose             ✓ brief-add ✓
```

`checks.sh` runs in one round (about 5.5 minutes each here):

```
  before                                     after
  builder                ██████  5.5         builder (own tests)   ░    ~0
  builder's stop hook    ██████  5.5         stop hook, by sha     ██████  5.5
  prose-writer           ██████  5.5         prose-writer          ░     0
  gate, same commit      ██████  5.5         gate, reused PASS     ░     0
                         ─────── ~22 min     gate, after prose     ██████  5.5
                                                                   ─────── 5.5–11
```

We considered keeping prose in every round (34a's rule), which keeps the ticks fresh but spawns an
agent with nothing to do, and an agent that sorts findings between the builder and the
prose-writer, which costs a model call per round and guesses where a tag is exact. Letting the gate
trust the builder's own run was ruled out: only a script-run result counts. The cost of this
design is one more contract every reviewer must keep, the tags, and a route table that every new
kind of work has to join.
