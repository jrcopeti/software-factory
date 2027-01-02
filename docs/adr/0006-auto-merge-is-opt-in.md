# 6. Auto-merge is opt-in

Status: accepted, 2026-12-06

amended_by: PR #288, 2026-12-17. The first version said `escalate_paths` covers the ADRs and the public
prose. The template's list does; this repo's leaves them out on purpose.
amended_by: PR #293, 2026-12-17. File escalations come only from `escalate_paths`, and the template lists
`.github/*` on both path lists.
amended_by: PR #571, 2026-12-29. `job merge` now sends a job to the owner when its newest commit wasn't gated
or its round is unreviewed.
amended_by: issue #579, 2027-01-02. `job merge` updates a branch through GitHub, runs no gate of its own, and reads
from the commits whether the code was reviewed.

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
`approved`. It does so when anything but clean base merges lies on top of the commit the round's `checks.md`
gated with a pass. The check runs after the failing-check refusal and after the branch is known to hold the newest
base, so nothing is merged. The owner's feedback then starts a round in which every reviewer runs.

The template lists `.github/*` on both lists. The gate fails a branch that modifies or deletes a CI file,
but it lets a new one through, and the approver reads only `escalate_paths`. With the entry on both, the
approver hands a new workflow to the owner itself, instead of approving it and being refused at
`job advance approved`.

`job merge` merges the PR. It runs no gate and pushes no commit, and the only merge it commits in the worktree is the
conflict merge that starts a round, which it doesn't push. The protected and escalate paths are checked again after it
takes in GitHub's merges of the base. A branch that is behind the base is updated with
`gh pr update-branch`. A conflict starts a round, or goes to the owner when git can't mark it, and the merge waits
for green checks on the updated head. Only checks GitHub reports for the branch's commit on origin count as green. The PR branch on origin must equal the local HEAD, and `gh pr merge` pins
the head commit ([ADR 18](0018-the-base-reaches-a-branch-by-a-clean-merge-or-a-round.md)). `job.json` records `merged_by`, `factory` or `owner`. The cost is that a merge
made without the owner reading the diff is a merge the owner did not review: the paths above and the
green checks are what stand in for that.
