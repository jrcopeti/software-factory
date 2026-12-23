# Improvements: devlog

## 2026-12-22: Epic planned (IMP-1 to IMP-3)

The owner wanted one epic for factory improvements that fit no other plan, with the prefix `IMP`.
It starts with three steps: a reserved row another agent will plan, a check that the factory runs
from a fresh checkout, and an agent that collects what finished jobs leave open.

What the grill found first:

- Job worktrees already branch from `origin/<base>`. A stale local base only hurts the
  orchestrator, which runs the checkout's own `factory/bin` scripts, skill text, agents and
  `config.json`.
- Preflight fetches and fast-forwards the brain but never looked at the repo's own base branch.
- Leftovers sit in many files (`build.md`, the PR body, the decisions, the spec, every review's
  Notes, the tour JSON), and the orchestrator reads only the first line of each.
- A tour runs only for a PR over `pr_tour.when_files_over` files that the factory did not merge.

The grill settled these:

- **IMP-1** is a real row filed with `--no-factory`, so it holds the number and nothing is built.
- **IMP-2:** preflight only warns and the factory skill pulls. The skill pulls only on the base
  branch with no tracked changes and a base that is only behind; otherwise it stops. It pulls before
  resumed jobs too.
- **IMP-3, the shape:** a background agent per finished job, not the orchestrator reading files and
  not a skill the owner runs by hand. First planned as a `general-purpose` spawn like pr-body, on
  the belief that a new agent file needs a `models.<name>` key. That was wrong: preflight's model
  check is a fixed list. The brief is too long for a paragraph in the skill, so it is an agent file.
- **IMP-3, the name:** the owner first called it `revise`. In English that means to change
  something, and the agent changes nothing, so it is `recheck`.
- **IMP-3, the weight:** the owner first put recheck before the merge, so a `FIX` verdict would hold
  the auto-merge. That makes it a second approver. Three options were compared: recheck blocks,
  recheck only reports, recheck feeds the approver. The owner chose the report, because the approver
  already reads the same files for its decision. ADR 15 records the three.
- **IMP-3, the tour:** judged only when one exists, and only items that state something about the
  code, not items that ask the author a question.
- **One step for IMP-3,** not one for the agents' leftovers and one for the tour.

Written with this plan: the Recheck term in `GLOSSARY.md` and ADR 15.

The code review of this plan found four gaps in IMP-3, all fixed in the row before the PR opened:
the owner must add the `recheck` block to the protected `factory/config.json` before the step is
queued, because a test compares its keys with the template's; a merged job's `origin/<base>` is
stale until fetched and its worktree and branch are gone; the owner-merge rule in the factory skill
would have stopped recheck; and `docs/agents.md` doesn't exist until EXT-33.

## 2026-12-22: IMP-1 written after the work (#471, #472)

IMP-1 was a reserved row. Its work was done by hand in the owner's session, as an audit of the
`add-step` and `plan-epic` skills, so this entry and the row were written afterwards and the factory
built nothing.

What the owner asked for:

- both skills carry the rule for a pipe inside a cell, and never renumber or edit other rows;
- a dry run of `sync-issues.py` before the plan PR, because twice a Summary over 30 words was merged
  and refused only afterwards (DSB-8b and DSB-6a, each needing a fix PR);
- no question before opening the plan PR, and no approval of the dry run after the merge.

#471 gave the two skills one tail: review, fix, dry run, plan PR, owner review, filing. It also fixed
drift found in the audit: `plan-epic` named the script by a path that doesn't resolve, staged only
the plan for review, and wrote the glossary and ADRs before it branched.

The owner merged #471 before any review. `/code-review` and an adversarial run on the merged change
then found that dropping the approval left a gap: the pre-PR dry run was never shown to the owner,
so `--yes` could apply an `update` or a `close` nobody had read. #472 closed it over two review
rounds:

- the review message carries the dry-run output, and merging approves its lines;
- the post-merge dry run is clean only when it exits zero and prints those lines and no other;
- anything else stops the filing, and after the owner's word the step starts again from the pull;
- a local `git diff` shows whether the PR's rows are on the base branch, with no `gh pr view`;
- the filing is done only when `--yes` exits zero.

Decided along the way:

- **One tail, two texts.** The shared steps stay written out in each skill, and `SharedTailTest`
  fails when a shared sentence drifts. A single shared file was considered and left out, because
  `add-step` must be readable without `plan-epic`.
- **`--offline` stays in `add-step`'s preflight.** It only skips the brain fetch, and `gh` is still
  checked.
- **README step 3 is not pinned by a test.** It is prose.
- **The Follow-up entry in `GLOSSARY.md` is unchanged.** It says agents never file a follow-up's
  issue; `add-step` files one only after a merged plan PR. The wording is the owner's to settle.

Sandbox runs of both skills (a local remote and a stand-in `gh`) showed the first tail removing the
merge poll, the approval question and the trailing dry run. On the second round the new and the old
text both passed every check, so those runs show the text works, not that it beats #471's.

## 2026-12-23: IMP-3 the recheck agent (#490)

Step 3 adds the recheck agent. `.claude/agents/recheck.md` has the approver's tool list and writes
one file, `recheck.md` in the job folder. It reads the job's stage first and judges against the
job's branch, or against `origin/<base>` after a fetch when the job is merged or the branch is gone.
It reads code only through git against the main checkout. It reads follow-ups proposed in `build.md`
and the PR body, every decision, the spec's Assumptions and Out of scope, every review's Notes, the
findings a review marks as not caused by the change, `[REASONED]` findings in a passing review, and
the tour's items. Each item gets `FOLLOW-UP`, `SKIP` or `DONE`, and a tour item with no `file:line`
is counted as not judged.

The factory skill runs it as approve step 4 when `recheck.enabled` is on, for a job that ends
`merged`, `approved` or `needs-human`, after the tour returns or fails. It is the one agent still
spawned and waited for after the owner merges the PR. The run summaries print the first line of
each `recheck.md`. `preflight` fails when `recheck.enabled` is true and `recheck.model` is not a
model name or the agent file is missing.

Decided along the way:

- **The config block landed first.** The owner added the `recheck` block to `factory/config.json`,
  `templates/config.json` and the README config table in #489, so this step's template task was
  already done. The template keeps `opus` as its model.
- **`docs/agents.md` is left to EXT-33.** The file is not on the base yet.

Round 1 review changed it: the agent now strips `origin/` from the header's Base before it fetches
and judges against a commit sha, so a branch deleted mid-run doesn't matter. A second approve pass
waits for a running recheck, a finished one is reported to the owner, the run summaries print only
reports from this run, and preflight treats only a real `true` as on.
