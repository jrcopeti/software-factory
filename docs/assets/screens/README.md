# README screenshots

The pictures in the root README are drawn from the twelve [demo jobs](../../../GLOSSARY.md) in `jobs/`.
Each is one of this repo's own job folders, copied from the owner's checkout. Each shows a state that
job was really in: four are kept whole, and eight are set back to an earlier move read from their own
`events.jsonl`.

## The jobs

| Job | Shows | Column | Cut at the move (UTC) |
|---|---|---|---|
| `163-IMP-3-the-recheck-agent` | `needs-info`, round 0 | Intake | intake -> needs-info, 2026-12-23 00:51:43 |
| `173-PBP-5-root-readme-rewrite` | `spec`, round 0 | Spec | intake -> spec, 2026-12-24 13:49:44 |
| `168-DSB-14a-card-links-one` | `build`, round 3 | Build | review -> build, 2026-12-24 02:04:42 |
| `171-PBP-3-agents-and-skills` | `gate`, round 3 | Build | build -> gate, 2026-12-24 13:25:32 |
| `162-IMP-2-warn-when-the` | `review`, round 5 | Review | gate -> review, 2026-12-23 10:30:21 |
| `160-DSB-13-light-mode` | `approve`, round 2 | Approve | review -> approve, 2026-12-22 23:31:04 |
| `170-PBP-2-dashboard-guide` | `needs-human`, round 2 | Owner | approve -> needs-human, 2026-12-24 12:42:09 |
| `172-PBP-3a-guide-names-every` | `approved`, round 2 | Owner | approve -> approved, 2026-12-24 14:19:14 |
| `159-DSB-11-archive-and-unarchive` | `merged`, whole | Done | none |
| `161-DSB-14-the-redesign` | `merged`, whole | Done | none |
| `155-MUT-7a-remove-a-reviewer` | `merged`, whole | Done | none |
| `114-PRW-18-smoke-runs` | `rejected` at intake, whole | Done | none |

A set-back job's `events.jsonl` ends at its cut. It keeps only the reports written at or before the
cut, and its `job.json` takes the cut's stage and round, with no end time and no merge fields.

Two things on a set-back card can't be read back from the files as they were at the cut:

- The card keeps the job's final cost and tokens. Nothing records what they were at the cut.
- Its `started` is shifted when `capture.py` runs, in the temp copy only, so the card shows the real
  time from the job's start to its cut at the script's fixed clock.

## The scrub

Every copy went through these steps:

1. `job.json` loses its `brain` and `worktree` fields.
2. Each `spec.md` loses its `## Brain context` section.
3. Each `checks` line of `events.jsonl` loses its `key` field. gitleaks flags it, and nothing reads it.
4. Every home path becomes `~`.
5. No file names a brain note or quotes brain text.

`tests/test_repo_screens.py` fails when a demo job breaks one of steps 1 to 4 (a `## Brain context`
heading in any file counts), names a brain file by its path (`taste.md`, or a `.md` file under
`archive/`, `decisions/`, `guidelines/`, `inbox/`, `intents/`, `notes/`, `projects/` or `sources/`),
or holds a file that is not `job.json`, `events.jsonl` or a `.md` report. The brain's `skills/` is
left out, because this repo's own `.claude/skills/` paths would match it. No test can tell quoted
brain text, so that half of step 5 is checked by reading.

## Drawing the pictures again

From the repo root:

```bash
python3 docs/assets/screens/capture.py
```

It needs `agent-browser`, `exiftool` and Python 3.10 or newer. It serves the dashboard from a temp
copy of these jobs, with `fake_gh.py` standing in for `gh`, at a fixed clock and in UTC. It writes
`board.png`, `drawer.png`, `needs-human.png`, `dashboard.png` and `run.png` here, strips their
metadata, and prints each card's elapsed time.

`run.png` is `run.html` rendered: a `/factory run` session laid out from job 159's events. Its last
lines are what `factory/bin/job summary` prints for that job in the temp copy. Cost comes from Claude
Code transcripts, which the demo jobs don't carry, so that summary shows `$0.00`.
