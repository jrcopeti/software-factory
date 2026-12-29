# 6. Auto-merge is opt-in

Status: accepted, 2026-12-06

amended_by: PR #288, 2026-12-17. The first version said `escalate_paths` covers the ADRs and the public
prose. The template's list does; this repo's leaves them out on purpose.
amended_by: PR #293, 2026-12-17. File escalations come only from `escalate_paths`, and the template lists
`.github/*` on both path lists.
amended_by: PR #571, 2026-12-29. `job merge` now sends a job to the owner when its newest commit wasn't gated
or its round is unreviewed.

[ADR 4](0004-only-the-owner-merges.md) says only the owner merges. That is still the default. The owner
may turn on `auto_merge.enabled` in `factory/config.json`, a protected path, so no agent can switch it
on. It is off when the block or the key is missing.

When it is on, `factory/bin/job merge <n>` is the only place the factory merges: it runs
`gh pr merge --merge` for an `approved` job, once. The approver still only recommends; it never
merges. The factory skill calls `job merge` after `approved` and never merges any other way.

Some PRs never auto-merge. `job merge` refuses, and leaves the job `approved`, when the PR has no checks
or any check is pending or failing, when any added, changed, deleted or renamed file matches
`protected_paths` or `escalate_paths`, or when `escalate_paths` is empty or missing, so turning it on
before the lists are set merges nothing. The same helper that stops `advance approved` on an escalate
match does this check, so the two lists are kept in one place. `escalate_paths` covers the factory
scripts, so a PR that changes how the factory merges goes to the owner. The approver escalates a file
only when it matches `escalate_paths`. The template's list also has the ADRs, the public prose and
`AGENTS.md`. This repo's list leaves the ADRs and the public prose out by the owner's choice, so a PR that
touches only those files is not escalated for the files it touches.

One more case differs from those refusals: `job merge` moves the job to `needs-human` instead of leaving it
`approved`. It does so when `unreviewed` in `job.json` names the job's round, or when HEAD isn't the commit the
round's `checks.md` gated and that commit doesn't contain HEAD. The check runs before the PR's checks are read
and before the sync, so nothing is synced, pushed or merged. The owner's feedback then starts a round in which
every reviewer runs. The exception is a resolver's unpushed merge that waits for `job resolve-check`: the job
stays `approved`.

The template lists `.github/*` on both lists. The gate fails a branch that modifies or deletes a CI file,
but it lets a new one through, and the approver reads only `escalate_paths`. With the entry on both, the
approver hands a new workflow to the owner itself, instead of approving it and being refused at
`job advance approved`.

Before it merges, `job merge` syncs the branch with the base by a merge commit, runs the gate again and
pushes the job branch with a plain `git push`. It never rebases, never force-pushes and never pushes to
the base. A conflict is aborted and a failing gate stops it; either way the job goes to `needs-human`
and nothing merges. The push names the job branch, the PR branch on origin must equal the local HEAD, checks are read again after a sync push, and `gh pr merge` pins the head commit. `job.json` records `merged_by`, `factory` or `owner`. The cost is that a merge
made without the owner reading the diff is a merge the owner did not review: the paths above and the
green checks are what stand in for that.
