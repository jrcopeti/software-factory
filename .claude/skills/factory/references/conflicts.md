# Conflicts with the base

The factory skill's steps for a PR that conflicts with its base. `SKILL.md` says when to read this
file. Bold names such as **Auto-merge**, **Spawning agents** and **Stopping a job's agents** are
sections of `SKILL.md`, and `<header>` is the job header it defines.

## Conflicts with the base

What you do depends on the job's stage.

**An `approved` job**: run `factory/bin/job advance <id> build`. It needs no feedback from the owner. It fetches
the base, commits the merge with git's conflict markers in the files, doesn't push it, and starts a conflict
round with a fresh round budget. The `labels.approved` label comes off and the PR gets a comment headed
`### Factory: conflict round`. Two exceptions:

- A small conflict already recorded by exit 3 from `job merge` follows the small-conflict steps below. A
  `small_conflict` in `job.json` that already has a `merge` is from an earlier round and doesn't count.
- Never run the move while `resolver-<id>` is running.

After the command, read the stage in `job.json`, not only the exit code, because a handover to the owner also exits
non-zero:

- `build`: the round started. Follow `job next`, which names the builder and the files with markers.
- `needs-human`: git can't mark the conflict, for example because one side deleted the file. No round started.
  Give the owner the text of the PR comment headed `### Factory: conflict for the owner` once: it names the files and
  the commands. Start nothing.
- `approved`: the move was refused, for example because the worktree has uncommitted changes or the branch on origin
  has commits the worktree lacks. Report the refusal. The same command can be run again once its cause is gone, and
  `job merge` is not run before that.

**A `needs-human` job**: start nothing. Tell the owner that the job's next round resolves the conflict and that any
feedback starts it, for example `resolve the conflict with the base`.

## A small conflict from `job merge`

`job merge` syncs the branch with the base before it merges. When it returns, read its exit codes as **Auto-merge**
says: 0 means merged, and only its refusals for checks that aren't green yet, including the one right after a sync, are retried.
Only its exit 3, with a `SMALL-CONFLICT` line, follows the small-conflict steps below.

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
     a later `job merge` refuses or goes to the owner. Report it with the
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
   3-call limit.

## Fixes the owner makes by hand

Report the command and wait: the orchestrator never runs these itself.

- **The branch on origin has commits the worktree lacks**, for example because the owner resolved the
  conflict on GitHub. `job feedback` takes in a clean merge of the base that GitHub made, without the owner,
  when the worktree is only behind, and so does the conflict round. Otherwise both refuse and print the command that
  takes the commits in. After the owner has run it, send the feedback again, or run `factory/bin/job advance <id> build`
  again when it was the conflict round that refused, whether or not the PR still conflicts. The printed command depends on the
  worktree:
  - It is only behind: a fast-forward.
  - It has diverged, because it also has commits that aren't on origin: a merge of origin's branch
    and a push, which keeps the commits of both sides. If the merge conflicts, the owner resolves and
    commits it, then runs the push. When an earlier try left conflict markers in the
    worktree, the merge and the push are printed as two commands. While any file still holds markers, the
    owner doesn't push: the next round's builder resolves them. Once the owner has resolved and committed
    them all, they run the push.

  A builder blocked on such commits writes `STATUS: BLOCKED`, and the job goes to `needs-human`. Send the
  owner's feedback then, and give them the command if `job feedback` prints one.
- **The job has no PR, and its builder is `BLOCKED` on something from the base or on commits that its
  branch has only on origin.** The owner's feedback is enough once the job is `needs-human`, because the
  round starts on the newest base. If `job feedback` refuses because of a commit only origin has, do
  as the item above says.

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
