# Conflicts with the base

The factory skill's steps for a PR that conflicts with its base. `SKILL.md` says when to read this
file. Bold names such as **Auto-merge**, **Spawning agents** and **Stopping a job's agents** are
sections of `SKILL.md`, and `<header>` is the job header it defines.

## Conflicts with the base

When a PR conflicts with the base, run `factory/bin/job sync-base <n>` (it takes an `approved` or
`needs-human` job). Don't resume the builder for a conflict. `sync-base` also runs before the
owner's feedback is sent, as **/factory <anything>** says. `job merge` runs the same sync before
it merges, but read its exit codes as **Auto-merge** says: 0 means merged, and only its
refusals for checks that aren't green yet, including the one right after a sync,
are retried. Only its exit 3 follows the small-conflict steps below, exactly as
from `sync-base`. Read `sync-base`'s result by exit code:

- **0**: the branch is up to date, or the base merged in. A conflict only in `PLAN.md`,
  `DEVLOG.md` or `CHANGELOG.md` was resolved by script, gated and pushed, and the
  resolved hunks were posted on the PR. No reviewer runs, and an approved job stays approved.
  On a `needs-human` job it can also mean a merge that was pushed with a failing gate: the line
  then says `failing gate` and names the round's `checks.md`, and the job stays `needs-human`.
  With feedback waiting, send it as **/factory <anything>** says. With none waiting, tell the owner
  that the PR's last gate failed and that it must not be merged until a round has fixed it.
- **3**, with a `SMALL-CONFLICT` line: a small conflict, waiting for one resolver. See below.
- **any other non-zero exit**: report its message once and don't retry. The one exception is an
  `approved` job whose merge failed the gate while the owner's feedback waits: run `sync-base` once
  more, as **/factory <anything>** says. A conflict that needs the owner leaves the job
  `needs-human` and the worktree at its pre-merge head. So does a gate FAIL on the merge, but only for
  an `approved` job: it undoes the merge and moves the job to `needs-human`. A gate that crashes with no
  FAIL verdict does the same to an `approved` job, but don't sync again: tell the owner. Otherwise the script
  refused, for example because the branch on origin isn't the local HEAD, tracked files have
  uncommitted changes, the push failed, the gate gave no verdict on the merge twice, or a
  `needs-human` job's gate crashed with no FAIL verdict for the merge. Then the job keeps its stage,
  and any merge it made is undone.

`job` decides whether a conflict is small: the job is `approved`, the conflicted files are text
that both sides still have, none matches `protected_paths` or `escalate_paths`, the conflicted
lines are at most `conflicts.small_lines`, and no resolver has tried this base commit before. For a
small conflict it aborts the merge, records it in `job.json` `small_conflict`, prints
`SMALL-CONFLICT <id> base=<sha> files=[...] lines=<n> small_lines=<n> model=<m>` and exits 3.
Nothing is pushed, no label changes, and the job stays `approved`. Any other conflict goes
to `needs-human`. The `conflicts` block is optional in `factory/config.json`: when it is missing,
`job` uses its own defaults, and the line prints the values it used.

Then:

1. **Spawn one resolver.** `subagent_type` `conflict-resolver`, named `resolver-<id>`,
   with `model` from the line's `model=`, and the prompt `<header>` followed by the whole
   `SMALL-CONFLICT` line. The agent holds the brief: it merges the recorded base commit,
   commits, and never fetches or pushes. There is only one resolver, with no second
   attempt, whatever it replies. The resolver writes its report to
   `<job folder>/resolver-<k>.md`, where `k` is the length of `resolver_bases` in `job.json`.
2. **When it returns, run `factory/bin/job resolve-check <n>`**, whether it replied
   `RESOLVED` or `BLOCKED`: `resolve-check` judges the worktree, not the reply. Then
   read the job's stage in `job.json`, not the exit code, because a gate failure on an
   accepted merge also exits non-zero. Each stage has one action:
   - `needs-human`: the merge was refused (HEAD isn't a merge of exactly that base into
     the recorded head, it changes a file that didn't conflict, a conflict marker is
     left, or it differs from either parent by more than `small_lines` in the conflicted
     files), and `job` reset the worktree to the pre-merge head. Report it and stop.
   - `approved`, unchanged: `resolve-check` refused before judging the merge, because the
     worktree had uncommitted changes or the branch on origin moved. The worktree still
     holds what the resolver left, and `job` won't try a resolver for this base again, so
     a later `sync-base` or `job merge` refuses or goes to the owner. Report it with the
     refusal and stop: the owner decides what to do with the worktree and the branch.
   - `gate`: the merge was accepted, and either the gate wrote no verdict for it or the push
     failed; the refusal says which. Report it and stop: don't run the gate or any review.
     After a failed push, as after no verdict, `job next` names
     `factory/bin/job resolve-check <id>`, which gates the merge again (reusing a recorded PASS)
     and pushes it.
   - `prose`: the merge was accepted, a conflicted file is on `prose_paths`, and
     nothing has been gated or pushed yet, or the gate failed on it and the fix pass is the
     prose-writer's: follow `job next`, which names the prose-writer.
   - `build`: the merge was accepted and the gate failed on it: follow `job next`, which names
     the builder with the gate's failure.
   - `review`: the merge was accepted, gated and pushed: go to step 3.

   Whenever the merge was accepted (`gate`, `prose`, `build`, `review`), a new round started
   with a fresh round budget, and the `labels.approved` label came off.

   If the resolver returned without writing `resolver-<k>.md`, write it yourself, and only
   after `resolve-check` has run, never before. When the merge was accepted (stage `gate`,
   `prose`, `build` or `review`), the first line is `RESOLVED <short sha>`:
   `small_conflict.merge` when it is set, otherwise the merge commit `resolve-check` named, or
   the worktree's `git rev-parse --short HEAD`. When the merge was refused (`needs-human`, or
   `approved` unchanged), the first line is exactly
   `BLOCKED: resolver ended without a report`.
3. **Review the merge commit only.** Tell every reviewer `job next` names to review the diff of
   `job.json` `small_conflict.merge` against each of its parents, not the whole PR, plus
   the prose-writer's commits after `prose.head` when the prose-writer ran. After that the job
   goes on as usual through `job next`: review files, `CHANGES` to the builder or the
   prose-writer, the approver. `escalate_paths`
   still blocks `approved`, and with auto-merge on, `job merge` runs again within the
   3-call limit, except while the owner's feedback waits: then sync again and send it first.

## Fixes the owner makes by hand

Report the command and wait: the orchestrator never runs these itself.

- **The branch on origin has commits the worktree lacks**, for example because the owner resolved the
  conflict on GitHub. For an `approved` or `needs-human` job, `sync-base` and `job feedback` refuse
  and print the command that takes them in. After it, run `sync-base` again. The command depends on
  the worktree:
  - It is only behind: a fast-forward.
  - It has diverged, because it also has commits that aren't on origin: a merge of origin's branch
    and a push, which keeps the commits of both sides. If the merge conflicts, the owner resolves and
    commits it, then runs the push.

  A builder blocked on such commits writes `STATUS: BLOCKED`: once the job is `needs-human`, run
  `sync-base` and give the owner the command it prints.
- **The job has no PR, and its builder is `BLOCKED` on something from the base or on commits that its
  branch has only on origin.** `sync-base` can't take the job. Run it once the job is `needs-human`:
  its refusal prints the command. It fetches, merges `origin/<branch>` when origin has the branch
  (it may hold a merge the owner made on GitHub), and then merges `origin/<base>`. After the owner
  has run it, send their feedback, and the next round starts at that head. `job feedback` doesn't
  check a job with no PR, so nothing else names a missing commit.

## Resuming a small conflict

An `approved` job with a `resume` row noted `resolver merge waiting for resolve-check` is a small
conflict whose session died: run `factory/bin/job next <id>` and follow it. It checks the worktree
and prints one of three things:

- `run: none` with a note, for a dirty worktree or an unfinished merge: tell the owner to clean
  the worktree or run `git merge --abort`, and start nothing for that job. Once the owner says it
  is clean, run `job next` again.
- `run: factory/bin/job resolve-check <id>`, for a commit on top of `small_conflict.head`: run it
  and go on from step 2 above (read the stage in `job.json`).
- `run: conflict-resolver` with the rebuilt `SMALL-CONFLICT` line as the prompt, for a clean tree
  still at `small_conflict.head`, where the resolver never committed. Respawn `resolver-<id>` as
  step 1 says, with `model` from the line's `model=`.

This respawn finishes the one attempt a dead session cut short. It isn't a second attempt. `job`
never cleans the worktree itself, and neither does the orchestrator.
