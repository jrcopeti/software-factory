# 15. Recheck reports and never decides

Status: accepted, 2026-12-22

amended_by: PR #619, 2026-12-30. The first version had three verdicts, `FOLLOW-UP`, `SKIP` and `DONE`, and a
follow-up was anything worth doing. Recheck now asks what would block shipping, lists nothing that is already done,
and recommends a route for each follow-up: feedback on this job, or a follow-up job. It still reports and never
decides: the route is advice, and the first line only colours the report on the dashboard.

A finished job leaves things nobody collects. The builder and the approver propose follow-ups in the
PR body and the decision. Every review has a `## Notes` section, and a passing review can hold
findings it did not ask the builder to fix: the ones not caused by the change, and `[REASONED]`
arguments. A PR tour lists places where the code and the PR's description disagree. The orchestrator
reads only the first line of each of these files, to keep its context for the whole run, and the
owner sees them only by opening every file of every job.

So the factory gets a recheck agent. It reads those leftovers for one finished job, checks each one
against the code, and writes `recheck.md` in the job folder with a verdict per item: `FOLLOW-UP`
with a brief the owner can hand to `add-step`, `SKIP` with the reason, or `DONE` when the code
already handles it. The owner turns it on with the `recheck` block in `factory/config.json`.

**It reports, and nothing waits for it.** Recheck runs last, after the PR body, the merge and the
tour. It never blocks, moves or merges a job, and when it fails the owner gets one line and the job
carries on.

We looked at two stronger designs.

- **A `FIX` verdict that holds the auto-merge.** Recheck would run before the merge, and any item it
  judged wrong in this PR would leave the job `approved` for the owner. That makes recheck a second
  approver. The two can disagree: the issue carries the approved label, the PR is marked ready, and
  the factory refuses to merge. The weaker evidence would win, because a hold would mostly come from
  a tour item, and five reviewers have already passed the branch. And every false `FIX` spends the
  owner's attention, which is what auto-merge exists to save
  ([ADR 6](0006-auto-merge-is-opt-in.md)).
- **Recheck as input to the approver.** The tour and recheck would run after the reviewers pass, and
  the approver would read `recheck.md` before it decides. This keeps one judge and uses the stages
  the owner already knows. It also moves two agents in front of the approve stage, changes the
  approver's brief, and runs a tour on every large PR, merged by the factory or not. The approver
  already reads the notes and the reviews for its own decision, so the gain is small for that cost.

The owner chose the report. A defect that recheck finds after a merge costs one more small PR, filed
like any follow-up through a plan PR. That is the price of keeping one decision per job.

**It is an agent file, not a prompt in the factory skill.** The PR body and the tour run on a
`general-purpose` agent with a one-paragraph prompt. Recheck's brief is longer than a paragraph: the
list of sources, the verdict format, and the rule for which tour items get a verdict. It also reads
text other agents and the PR's author wrote, so it gets the approver's short tool list and no more.
The cost is one more core file for every project that installs the factory.

**A tour is never run for it.** Recheck judges tour items only when the job already has a tour, and
only the items that state something about the code at a file and line. A job the factory merged has
no tour, so its recheck covers the agents' leftovers alone.
