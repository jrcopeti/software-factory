# README screenshots

The pictures in the root README show this repo's own jobs on the dashboard. `capture.py` draws them.

## The images

- `dashboard.png`: the whole board in the dark theme, a card in every column. The README's hero.
- `dashboard-callouts.png`: the same board with numbered markers. The README's legend under it
  follows `CALLOUTS` in `capture.py`.
- `drawer.png`: job 159's drawer in the dark theme, open on `decision-3.md`, with numbered markers.
- `card.png`: job 159's card close up, set back to its `approved` move: all seven reviewers passed,
  and it waits for the owner's merge.

## The jobs the board is drawn from

Twelve [demo jobs](../../../GLOSSARY.md), each one of the owner's own job folders. Eight are set back
to an earlier move read from their own `events.jsonl`, four are kept whole. Only 159 is in the
repo: `capture.py` copies all twelve from the folder its `--jobs` argument names.

| Job | Shown as |
|---|---|
| `163-IMP-3-the-recheck-agent` | `needs-info`, round 0 |
| `173-PBP-5-root-readme-rewrite` | `spec`, round 0 |
| `168-DSB-14a-card-links-one` | `build`, round 3 |
| `171-PBP-3-agents-and-skills` | `gate`, round 3 |
| `162-IMP-2-warn-when-the` | `review`, round 5 |
| `160-DSB-13-light-mode` | `approve`, round 2 |
| `170-PBP-2-dashboard-guide` | `needs-human`, round 2 |
| `172-PBP-3a-guide-names-every` | `approved`, round 2 |
| `159-DSB-11-archive-and-unarchive` | `merged`, whole |
| `161-DSB-14-the-redesign` | `merged`, whole |
| `155-MUT-7a-remove-a-reviewer` | `merged`, whole |
| `114-PRW-18-smoke-runs` | `rejected` at intake, whole |

A set-back job's events end at that move, and it keeps only the reports written by then. Its card
keeps the job's final cost and tokens, and its start is shifted so the card shows the real time from
the job's start to the move.

## The one committed job

`jobs/159-DSB-11-archive-and-unarchive/` is the only job in the repo. It is the job the drawer and
the close-up card show, so a reader can check both pictures against its files. It is kept whole,
scrubbed. The close-up's cut to `approved` is made in the temp copy only.

## The scrub

Every copy, the temp ones and the committed 159, goes through these steps:

1. `job.json` loses its `worktree` field. The committed 159 also loses `brain`. The temp copies keep
   it, so the cards show their "brain @ <commit>" line. The line has no file count for these demo jobs,
   because their specs were accepted before the count was stored. The committed pictures still show the
   older count until they are drawn again.
2. Each `spec.md` loses its `## Brain context` section.
3. Each `checks` line of `events.jsonl` loses its `key` field. gitleaks flags it, and nothing reads it.
4. Every home path becomes `~`.
5. `digest.md` is never copied, because it holds the full text of the owner's private rules.

`tests/test_repo_screens.py` checks the committed 159 for these steps, that it names no brain
file, that it holds only `job.json`, `events.jsonl` and `.md` reports, and that a demo job never
holds a `digest.md`. It also runs the copy, scrub and cut on a temp folder.

## Drawing the pictures again

From the repo root:

```bash
python3 docs/assets/screens/capture.py --jobs <the owner's factory/jobs>
```

It needs `agent-browser`, `exiftool` and Python 3.10 or newer, and fails without `--jobs` or when
that folder lacks one of the twelve jobs. It serves the dashboard from a temp copy, with `fake_gh.py`
standing in for `gh`, in UTC and at the fixed clock `CLOCK`. It writes the four images here, strips
their metadata, and prints each card's elapsed time. It never writes a job file into the repo.
