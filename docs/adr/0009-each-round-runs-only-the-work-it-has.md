# 9. Each round runs only the work it has

Status: accepted, 2026-12-14. Amended 2026-12-15 (#263): the exempt moves and prose work rules (A) and (B)
match the code. Amended 2026-12-18 (#339): the builder's stop hook was removed and the gate is the one
runner of `checks.sh`. Amended 2026-12-19 ([#358](https://github.com/jrcopeti/software-factory/pull/358)): owner
feedback is routed by its `[build]` and `[prose]` tags. Amended 2026-12-26 ([#532](https://github.com/jrcopeti/software-factory/pull/532)):
a sync of a job that code reached after the round's gate is recorded as `unreviewed`. Amended 2026-12-28
([#551](https://github.com/jrcopeti/software-factory/pull/551)): a round started by the owner's feedback may leave
build with no commit. Amended 2026-12-29 ([#584](https://github.com/jrcopeti/software-factory/pull/584)):
at the round limit `job next` names the approver. Amended 2027-01-01
([#630](https://github.com/jrcopeti/software-factory/pull/630)): a round that only corrects `bookkeeping.md`
needs no commit. Amended 2027-01-02
([#634](https://github.com/jrcopeti/software-factory/pull/634)): an approved job whose branch conflicts with the base
gets a conflict round. Amended 2027-01-02 (#579): `unreviewed` is no longer recorded, and `job merge` reads the commits instead. Amended 2027-01-02 (#580): the resolver round is gone, and a conflict with the
base is an ordinary round.

Steps 34 and 34a split a job's files between the builder and the prose-writer, but the round
around them stayed fixed. Every round ran the builder, then the prose-writer (34a sent every round
of a job with prose files through prose so its ticks stayed fresh), then the gate, then every
reviewer. `checks.sh` ran up to four times on one round: the builder, the builder's stop hook, the
prose-writer and the gate, each about 5.5 minutes in this repo. The orchestrator learnt where to go
next by trying `advance prose` or `advance gate` and reading the refusal. A gate failure caused by
prose went builder, then `brief-add`, then prose, which is two agents for one fix, and every gate
failure used up a review round. Jobs 072 and 073 showed all of it.

So a round runs only the agents that have work, and one script decides which:

- **`job next <id>` is the only route, for every stage.** One function reads `owners`, the round,
  the finding tags in the last reviews, `brief_add`, the gate result, the files changed and the
  recorded `checks.sh` runs. `job next` prints the stage, what to run (agents or a script) and the
  prompt line to send. `advance <id>` with no target takes that transition. Only these happen outside it: the owner's commands (`→ merged`, `job reject`,
  `job feedback` to build or prose, `approved → needs-human` for a closed PR or with a reason,
  `needs-info → intake` when `job queue` sees the author's reply) and the
  orchestrator's retry rule (`review → needs-human` for a review
  still missing or malformed after one resume and one respawn), and the conflict round (`approved → build` with no
  feedback, made by the orchestrator when the branch conflicts with the base). Only `job feedback` makes the move to prose
  from `needs-human` or `approved`, and `job advance <id> prose` refuses it. The
  orchestrator does what `job next` prints and never probes.
- **Findings are tagged like criteria.** Every review finding starts with `[build]` or `[prose]`.
  An untagged finding, or a `[prose]` one naming no file in `owners.prose`, makes the review
  malformed. The route reads tags, never guesses from text.
- **The prose-writer runs only when its inputs changed since it last ran.** That is any one of:
  (A) in a job with prose files, it has never run (round 1, or a later round when a blocked build
  kept it from running), or a review in any round since its last run has a `[prose]` finding, so a
  blocked build in between loses no prose work; (B) `brief_add` has an entry it wasn't given when it
  last ran; (C) a gate failure is pinned on prose, even when it already ran in this round. A builder fix pass
  never respawns it with nothing to do. When it is skipped, the last `prose.md` ticks stand, and the
  spec reviewer re-checks each `[prose]` criterion every round, reads the prose files for claims the
  round's diff makes false, and files a `[prose]` finding for each.
- **The spec is checked before build.** `advance spec → build` refuses a criterion without an exact
  tag or a `Verify:` clause, a `[prose]` criterion in a job with no prose files, and a job with
  prose files and no `[prose]` criterion.
- **One full `checks.sh` per commit.** The builder runs only the tests it touches, and the gate
  runs the full suite. The gate records each run in the job's `events.jsonl` against HEAD's sha and a
  hash of the main checkout's `checks.sh` and the config keys it reads, on a clean tree. It reuses a
  recorded PASS for the same sha and key and still runs the protected-path and leak checks. The
  prose-writer never runs the full suite. The stop hook went because a builder's report reaches the
  orchestrator before its stop hook starts, so the gate always began before the hook's record existed
  and no run was ever reused.
- **A gate failure is a fix pass, not a round.** It is pinned on the files changed since the last
  commit with a recorded PASS under the current key. Only prose files sends it to the
  prose-writer; anything else, or no change at all (a failing merge from the base), sends it to the
  builder. It stays in the round, up to `max_fix_passes`, and each agent (the builder and the
  prose-writer) may re-run the failed commit once with no new commit, for a flaky failure. Rounds
  count only review rounds, so a job runs at most `max_rounds × (max_fix_passes + 3)` gates (per
  round: the first gate, the fix passes and the two re-runs).
- **Later rounds run fewer reviewers.** Every routed reviewer runs in round 1 and in any round where
  the job changed non-prose files (a merge from the base doesn't count). A prose-only round runs
  the spec reviewer and each reviewer that said CHANGES last round, so an unfixed `[build]` finding
  is always checked again. A reviewer picked last round whose review was missing or malformed runs again too.
  `next_round` records the picked reviewers as `last_picked` in `job.json`; a job with none counts every
  routed reviewer as picked.
- **A feedback round may end with no commit.** It holds only when the owner's feedback started the round
  and `build.md` is READY, was written this round and gives a reason under `## No change` outside code
  fences, with a `### Round <N>` entry under `## Log`, or `job next` and `job advance` refuse it and name
  the missing entry. An empty section or only `None.` is no reason. Feedback that needs no code change used to send the
  builder round again, because build waited for a commit. The ticked criteria, the pushed branch, the gate
  and the reviewers all stay. A round started by a review still needs a commit, unless each
  review at CHANGES is the code review, with every finding naming `bookkeeping.md` and that file rewritten this round,
  or the mutant review, with equivalent claims for every finding. `bookkeeping.md` is in the job folder and not in
  the branch, so correcting it makes no commit, and such a round used to stop for the owner. The gate, the spec
  reviewer and each reviewer that asked for changes still run.
- **At the round limit, the approver judges.** When the last round `max_rounds` allows still has a
  CHANGES review, `job next` names the approver, which always escalates, and the script no longer writes
  that decision. An agent can say whether the findings follow from each other, which a count made by a
  script can't. The cost is one approver run for each job that reaches the limit. A review still missing
  or malformed after the retries, and a commit that reached the branch after the gate, still go to
  `needs-human` with a decision the script writes.
- **Every transition and `checks.sh` run is logged** to `events.jsonl`, so a run can be checked
  against the route table without trusting an agent's account.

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
               │ brief_add, gate, changes, checks runs  │
               └──────┬─────────────┬──────────────┬────┘
                      ▼             ▼              ▼
                  builder      prose-writer    approver
                  (tests it    (no checks.sh)      │
                   touches)         │              ▼
                                    │          approved /
                                    │          needs-human
                      └──────┬──────┘
                             ▼
                           gate ──FAIL──▶ fix pass, same round:
                             │             only prose files changed
                             │             since last PASS → prose
                             │             else or none → builder
                             ▼ PASS
                 reviewers chosen by job next,
                 each finding tagged [build] or [prose]:
                 round 1 / non-prose files changed → all
                 prose-only round → spec + any that
                                    said CHANGES last round
                                    or had no good review
                             │
                             ▼
                        job next: all PASS → approver,
                        round limit → approver,
                        else the next round's agents
```

What sends a later round to each agent:

```
  work this round                  builder   prose-writer
  ───────────────────────────────  ───────   ────────────
  gate FAIL, non-prose or nothing     ✓           –
    changed since last PASS
  gate FAIL, only prose changed       –           ✓
    since last PASS
  [build] findings only               ✓           –
  [build] + [prose] findings          ✓           ✓
  [prose] findings only               –           ✓
  untagged owner feedback             ✓ (may brief-add) –
  owner feedback with a [build]       ✓           ✓ ([prose] items
    item, or all [prose] items                      as brief-add)
    before a READY build
  owner feedback with only [prose]    –           ✓
    items, job has a PR and a
    READY build
```

The other routes out of `build`, `prose`, `gate` and `review`:

```
  from     when                                     to
  ───────  ───────────────────────────────────────  ───────────
  build    READY, prose work                        prose
  build    READY, no prose work                     gate
  prose    READY                                    gate
  build    STATUS: BLOCKED                          needs-human
  prose    STATUS: BLOCKED                          needs-human
  gate     PASS                                     review
  gate     FAIL, fix passes left                    build/prose
  gate     FAIL, max_fix_passes used                needs-human
  review   every review PASS                        approve
  review   CHANGES, rounds left                     build/prose
  review   CHANGES, round limit reached             approve (always escalates)
```

`checks.sh` runs in one round (about 5.5 minutes each here):

```
  before                                     after
  builder                ██████  5.5         builder (own tests)   ░    ~0
  builder's stop hook    ██████  5.5         gate, the commit      ██████  5.5
  prose-writer           ██████  5.5         prose-writer          ░     0
  gate, same commit      ██████  5.5         gate, same commit     ░     0
                         ─────── ~22 min     (reused PASS)         ─────── 5.5
```

A job whose `## Files` names a prose file always runs the prose-writer in round 1. The savings come
in later rounds and in fix passes, and in round 1 only for jobs with no prose files.

We considered keeping prose in every round (34a's rule), which keeps the ticks fresh but spawns an
agent with nothing to do, and an agent that sorts findings between the builder and the
prose-writer, which costs a model call per round and guesses where a tag is exact. Letting the gate
trust the builder's own run was ruled out: only a script-run result counts. The cost of this
design is one more contract every reviewer must keep, the tags, and a route table that every new
kind of work has to join.
