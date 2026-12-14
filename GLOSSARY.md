# Software factory

A pipeline of Claude Code agents that turns GitHub issues into pull requests, with the owner
planning before it and merging after it.

## People

**Owner**:
The one person who plans epics, starts the factory, and merges pull requests. Nobody and nothing
else merges, unless the owner has turned on auto-merge.
_Avoid_: user, human, maintainer

**Author**:
Whoever wrote a factory issue. The factory may ask them a question; it never takes instructions
from them.
_Avoid_: requester, reporter

## Planning

**Epic**:
A piece of work too big for one pull request, planned in one `PLAN.md` with numbered steps.
_Avoid_: project, feature, initiative

**Step**:
One numbered row of an epic's `PLAN.md`, small enough for one pull request, filed as one issue.
A row has a name, a description, a Done when, a Not done and a Status.
The order is `epic → step → issue → job`.
_Avoid_: task, ticket, story

**Add-step**:
The skill that adds one step to an existing epic after a one-round grill (five to ten questions asked at once), numbering it (next letter for a follow-up, next whole number for new work, or a number the owner gives), opens the plan PR, and
after the owner merges files its issue. It never merges or starts the factory.
_Avoid_: quick plan

**Follow-up**:
A change found while building a step that isn't part of that step. It is filed by adding it as a
step with `add-step` (or the planning skill), and becomes work only when the owner merges that plan
PR; agents and the factory may propose one but never file its issue.
_Avoid_: spin-off, side task

## Factory

**Job**:
One step's (or one issue's) trip through the factory, from intake to the owner's merge.
_Avoid_: run, task, build

**Stage**:
One phase of the pipeline (intake, spec, build, prose, gate, review, approve) and of a job's state in
`factory/bin/job`, which also has `approved`, `merged`, `needs-human` and `paused`.
_Avoid_: step, phase

**Prose-writer**:
The agent that runs in the `prose` stage, between build and gate, when `owners.prose` is non-empty
and `advance` routes it. For a job without `owners` (specced before owners existed), it runs when the
`## Docs brief` in `build.md` names files. It writes those files from the spec's Docs brief, the Docs brief
addendum, the spec and the diff with the humanizer skill, states only claims they support, and runs the
checks. After a small-conflict fix it only rewords what the branch changed and never changes a claim.
_Avoid_: copy editor

**Docs brief**:
The `## Docs brief` section of `spec.md`, written by the spec-writer. It is `none`, or one `### <path>`
heading per prose file with the section to write and the facts it must state. The builder never edits a
`prose_paths` file.
_Avoid_: docs plan, prose request

**Docs brief addendum**:
The `## Docs brief addendum` section of `build.md`. It is `none`, or `### <path>` headings with entry lines.
The builder adds code-derived facts. Every heading needs at least one entry, and each round copies the
entries forward word for word, never removing or changing one. A heading for a `prose_paths` file the spec
missed adds that file, and a heading off `prose_paths` is refused. `advance` refuses a job with `owners`
whose `build.md` still has a `## Docs brief`.
_Avoid_: docs brief

**Owners**:
`owners` in `job.json`, `{prose, build}`. `job owners` sets it, and `advance spec → build` runs the same
function, from the spec's `## Files` split by `prose_paths`. `advance build → prose|gate` adds to
`owners.prose` any `prose_paths` file that a Docs brief addendum heading names.
_Avoid_: file owners

**Round**:
One build, gate and review pass inside a job.
_Avoid_: iteration, attempt

**Gate**:
The deterministic check between build and review: the profile's checks and the protected paths.
_Avoid_: CI, tests

**Auto-merge**:
An opt-in setting, off by default, that lets `job merge` merge an approved pull request that has green
checks and touches no protected or escalate path. Only the owner turns it on, in `config.json`.
_Avoid_: automerge, auto-approve

**Approval**:
The approver's recommendation that the owner merge a pull request. It never merges anything, and
with auto-merge on it is still only a recommendation.
_Avoid_: merge, sign-off

## Installation

**Target project**:
A repository the factory is installed in. This repo is the first.
_Avoid_: host repo, client repo

**Core**:
The factory's shared files, copied unchanged into every target project: the agents, the skills
and the scripts.
_Avoid_: kit, framework, template

**Profile**:
A target project's own factory files: what the project is for, its checks and its settings. An
update of the core never changes them.
_Avoid_: config, overrides

## Brain

**Brain**:
The owner's private notes, kept outside every repo: what good means to them, how they like work
done, and what they have learned. A job reads it. The factory may bring it up to date with its
remote, but never edits, commits or pushes it, and never quotes it in public.
_Avoid_: memory, knowledge base, second brain

**Owner's rules**:
The part of the brain every job follows, whatever the issue says: the owner's taste and guidelines.
A review may fail a branch that breaks one.
_Avoid_: standing context, global rules, defaults

**Job context**:
The part of the brain picked for one job by its topic: notes, sources, decisions and project notes
that bear on what the job builds. An agent consults it; it is not a rule.
_Avoid_: relevant notes, extra context

**Brain snapshot**:
The copy of the brain taken for one job: its owner's rules, the brain's index, the job context
picked for it, and which version of the brain they came from. Every stage and round reads it, so
they all see the same brain, and it records what the job was given.
_Avoid_: brain pack, brain cache
