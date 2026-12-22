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
