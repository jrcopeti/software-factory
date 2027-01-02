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

**Epic prefix**:
Three capital letters that stand for one epic, such as `PRW` for prose-workflow. A step is named by
the prefix and its number, as in `PRW-23`.
_Avoid_: code, tag, key

**Step**:
One numbered row of an epic's `PLAN.md`, small enough for one pull request, filed as one issue.
A row has the epic's prefix, a number, a name, a summary, tasks, a Done when and a Status. The
summary is one short plain paragraph of 15 to 30 words. The tasks and the Done when are each a
numbered list. A step is named by its prefix and number, as in `PRW-23` (see Epic prefix).
The order is `epic → step → issue → job`.
_Avoid_: ticket, story

**Task**:
One item in a step's Tasks list, the smallest piece of work. The order is `epic → step → task`.
Each task is written `**name**: imperative text`.
_Avoid_: subtask, item

**Add-step**:
The skill that adds one step to an existing epic after a one-round grill (five to ten questions asked at once), numbering it (next letter for a follow-up, next whole number for new work, or a number the owner gives), opens the plan PR, and
after the owner merges files its issue. It never merges or starts the factory.
_Avoid_: quick plan

**Follow-up**:
A change found while building a step that isn't part of that step. It is filed by adding it as a
step with `add-step` (or the planning skill), and becomes work only when the owner merges that plan
PR; agents and the factory may propose one but never file its issue. Recheck's `FOLLOW-UP` verdict is wider: it
also covers an item that recheck recommends as feedback on the job.
_Avoid_: spin-off, side task

**Close-out**:
The one step that records merged jobs in the tracked records: it marks each step's plan row done,
appends each devlog entry and adds each changelog line, in one pull request the owner merges or in
the branch of a plan change. It is not a job, and nothing in it is built or reviewed.
_Avoid_: bookkeeping job, release notes

## Factory

**Job**:
One step's (or one issue's) trip through the factory, from intake to the owner's merge.
_Avoid_: run, task, build

**Stage**:
One phase of the pipeline (intake, spec, build, prose, gate, review, approve) and of a job's state in
`factory/bin/job`, which also has `approved`, `merged`, `needs-human` and `paused`.
_Avoid_: step, phase

**Next**:
What `job next <job>` prints for a job, as three lines. `stage:` is where the job should be next, which may be the
stage it is already in. `run:` is the agents or script to run there, or `none`. `prompt:` is the line to send, with
`<header>` still to fill in, or a note to the orchestrator when nothing runs. At the round limit, when the last
round has a CHANGES review, it names the approver with the reviewers still at CHANGES in the prompt. When every
review passes, the prompt is the plain one. It changes nothing. It is the only route: `job advance <job>` takes its pick, and refuses any other stage unless the move is exempt (the owner's
commands, the orchestrator's retry rule for a missing or malformed review, and the conflict round the orchestrator starts).
_Avoid_: plan. Don't confuse it with `job route <job>`, which picks the agents.

**Move**:
One change of a job's stage. `job advance` makes it, and so do the commands that change a stage
(`job queue`, `job feedback`, `job reject`, `job merge`, `job resolve-check`, `job close-out`), each after checking the
files that justify it. A move that fails its checks is refused and changes nothing. Most moves are the
one **Next** picks. The exempt moves are the owner's commands, the orchestrator's retry rule for a
missing or malformed review, and the conflict round the orchestrator starts. `job sync-base` also moves an `approved` job to `needs-human`, when the
gate fails or crashes on the merge or a clash needs the owner.
_Avoid_: hop, jump

**Prose-writer**:
The agent that runs in the `prose` stage, before the gate, only in a round with prose work: the first round it can run in a job
with prose files, a round after a review with a `[prose]` finding, a round with new `brief-add` facts, or a gate
failure pinned on prose. It writes the files in `owners.prose` from the spec's Docs brief, `brief-add.md`, the spec and the
diff with the humanizer skill and states only claims they support. It never runs the full `checks.sh`, which
the gate runs, but it may run a single test that reads a file it changed. It ticks the `[prose]`
acceptance criteria in `prose.md`, which has the same shape as `build.md`, with a Log. After a small-conflict fix it only rewords what the branch changed and never changes a claim.
_Avoid_: copy editor

**Docs brief**:
The `## Docs brief` section of `spec.md`, written by the spec-writer. It is `none`, or one `### <path>`
heading per prose file with the section to write and the facts it must state. The builder never edits a
`prose_paths` file.
_Avoid_: docs plan, prose request

**Brief-add**:
A fact the builder learns from the code, or a `[prose]` item of the owner's feedback, passed to the
prose-writer. `job brief-add <id> <path> <fact>` appends `{round, path, fact}` to `brief_add` in `job.json`.
It works only in the `build` stage, only for a job with `owners`, and only for a path on `prose_paths`. A path
not yet in `owners.prose` joins it. `job feedback` appends one entry for each `owners.prose` file a `[prose]`
item names. No command edits or removes an entry. `advance build → prose`, `advance review → prose` and
`job feedback`'s move to prose write the entries to `brief-add.md` for the prose-writer.
_Avoid_: Docs brief addendum

**Owners**:
`owners` in `job.json`, `{prose, build}`. `job owners` sets it, and `advance spec → build` runs the same
function, from the spec's `## Files` split by `prose_paths`. `job brief-add` adds its path to
`owners.prose` when it isn't there yet.
_Avoid_: file owners

**Criterion tag**:
The `[build]` or `[prose]` tag on each acceptance criterion in the spec, naming the owner of the file the
criterion checks. `build.md` ticks the `[build]` ones and `prose.md` the `[prose]` ones. `advance` refuses
`build → gate|prose` while a `[build]` one is unticked and `prose → gate` while a `[prose]` one is.
`advance spec → build` refuses a criterion whose tag isn't exactly `[build]` or `[prose]`.
_Avoid_: criterion owner

**Spec check**:
What `advance spec → build` checks before it saves anything. `## Files` lists valid paths, and the Docs brief
names exactly its prose files. Each acceptance criterion starts with exactly `[build]` or `[prose]` and has a
`Verify:` clause. A `[prose]` criterion needs a prose file in `## Files`, and prose files need at least one
`[prose]` criterion. For a job with a brain pin, the Brain context has its three headings in order, each pinned
rules file is listed once as applying or not, each added note has its heading, and each passage is quoted under a
line of known roles. A job with no brain pin is refused a spec that has a Brain context. A refused spec leaves
`job.json` unchanged.
_Avoid_: spec lint

**Finding tag**:
The `[build]` or `[prose]` tag that starts every numbered finding in a review. `[prose]` means the whole
fix lies in an `owners.prose` file, and the finding names that file. Anything else is `[build]`. `job` counts
a `VERDICT: CHANGES` review with a missing or bad tag, or with no finding, as malformed.
_Avoid_: finding owner

**Feedback tag**:
The `[build]` or `[prose]` tag the owner may start each numbered item of `job feedback` with. Once one item is
tagged, every numbered item must carry exactly one of the two, and a `[prose]` item must name a file in
`owners.prose`, as a whole path: `templates/README.md` doesn't name `README.md`. Otherwise `job feedback`
refuses, names the item and writes nothing. When every item is `[prose]` and the job has a PR and a build
that starts with `STATUS: READY`, the job goes to the prose-writer with no builder run, unless the branch
conflicts with the base or a file still holds markers from an earlier conflict merge. Then it goes to the builder first, because only the builder resolves the markers of a conflict merge, and the
items are passed on to the prose-writer. Otherwise it goes to the builder, and the `[prose]` items still reach the prose-writer. On an approved job whose resolver merge
`resolve-check` accepted but that hasn't moved yet, `job feedback` refuses all-`[prose]` feedback and says
to run `job advance <id>` first. Untagged feedback goes to the builder, as
before, and the orchestrator adds no tag the owner didn't write.
_Avoid_: feedback label

**No-change round**:
A round started by the owner's feedback that the builder ends with no commit, because the feedback
needs no code change. The builder gives the reason in `build.md`, and the gate and the reviewers
still run. A round started by a review is never one.
_Avoid_: empty round, skipped round

**Round**:
One build, gate and review pass inside a job. Gate fix passes happen inside the round, so rounds
count review rounds. A round the owner's feedback starts begins with a merge of the newest base, made by script
with no gate of its own. When that merge conflicts, `job` commits it with git's markers, the round starts on that
commit and the builder resolves the markers first. A conflict round also starts on the base. Rounds a review starts get no such merge. When the last round a job may have ends in CHANGES, the job goes to the approver
and then to the owner.
_Avoid_: iteration, attempt

**Gate**:
The deterministic check between build and review: the profile's checks and the protected paths. It also runs the leak check when the brain is set. Its verdict is PASS or FAIL, written to `checks.md`.
A gate that can't check, for example because it can't read the PR body for the leak check, gives no verdict. It exits 2 with a `gate:` message before `checks.sh` runs and writes no `checks.md`. An unreadable PR body is not a leak finding.
The orchestrator runs a gate with no verdict once more. After a second one it reports the gate's message and stops that job. `sync-base` also retries once. After a second no-verdict it puts the branch back as it was before the merge and refuses, and the job's stage doesn't change.
After a FAIL on a base merge, `sync-base` puts the branch back as it was before the merge and send the job to the owner, but only when the job is `approved`. A `needs-human` job keeps the merge, which is pushed with its failing gate, and its stage doesn't change. After a second no-verdict the merge is undone in either stage.
The round's own gate judges the merge made when that round started.
_Avoid_: CI, tests

**Sync-base**:
`job sync-base <job>` merges the base into a job's branch, gates the merge and pushes it. It never merges the PR. The orchestrator no longer runs it for a conflicting PR, and the command itself still works as described here. The base also reaches a job's branch through the update GitHub makes when `job merge` asks for it, through the merge `job feedback` makes by script when the owner's feedback starts a round, through the conflict merge `job feedback` commits for a base that conflicts (the builder resolves its markers), through the conflict merge of a conflict round, through the conflict-resolver's merge of a small conflict, and through a merge the owner makes by hand, for example on GitHub or for a job with no PR.
It takes an `approved` or `needs-human` job only. `job feedback` doesn't need it first and no longer refuses a branch that is behind the base.
A clash the script can't settle puts the branch back and sends the job to the owner. A gate FAIL does so only for an `approved` job. For a `needs-human` job the merge is pushed and the next round fixes the failure. Only an `approved` job's small conflict goes to the resolver. A `git push` that reports failure is undone only when origin doesn't hold the merge.
_Avoid_: rebase

**Conflict merge**:
The merge of the base that `job` commits with git's conflict markers left in, when a round starts on
a branch that conflicts with the base. The builder resolves the markers by editing the files and
never makes the merge itself. A conflict git can't mark, as in a binary file, gets no conflict merge
and goes to the owner. That holds for a conflict round too: the approved job goes to `needs-human`.
_Avoid_: marker commit, builder's merge

**Clean base merge**:
A merge commit whose second parent is on the base and whose content is exactly what git makes of its two parents with no conflict. A script or GitHub may make it. Nobody reviews it, and `job merge` accepts only such commits on top of the commit the round's gate passed.

**Conflict round**:
The round an `approved` job gets when its branch conflicts with the base. `job advance <job> build` starts it with no
feedback, and `job merge` starts one too when auto-merge is on, on the conflict merge, with a fresh round limit. The approved label comes off, and the usual gate and
reviewers follow. The branch must conflict, or still hold markers from an earlier conflict merge: otherwise the command
refuses and names `job feedback`. A `needs-human` job is never moved this way.
_Avoid_: sync round

**Bookkeeping file**:
`bookkeeping.md` in a job's folder: the devlog entry and the changelog lines the builder wrote for
the job, which wait there until a close-out records them. The builder writes it in place of editing
the plan, the devlog or the changelog, and a job that builds a branch can't leave `build` without it.
The plan row's status is not in it, because the close-out knows the step, the pull request and the
merge date.
_Avoid_: notes, release note

**Fix pass**:
What a gate failure starts, inside the same round. `job next` pins the failure on the files changed
since the last commit with a recorded `checks.sh` pass under the current checks key, or since the base
when there is none. Files that only a base merge brought in don't count, but a file the branch also changed still does. `job next` skips a pass recorded on the failed commit itself, so a leak-check or
protected-path failure in a prose file still goes to the prose-writer. When only prose files changed,
the prose-writer fixes it. Anything else, or no change at all, goes to the builder. A gate failure after
`max_fix_passes` passes in a round sends the job to `needs-human`. For a flaky failure, each agent can
send the same commit back to the gate unchanged once per round. `fix.rerun` in `job.json` lists the
agents (`build`, `prose`) that have used their re-run, and an agent on that list is refused a second
one. `job.json` records the pass as `fix`, and the next round clears it.
_Avoid_: fix round

**Auto-merge**:
An opt-in setting, off by default, that lets `job merge` merge an approved pull request that has green
checks and touches no protected or escalate path. Only the owner turns it on, in `config.json`. `job merge` needs the newest base in the branch and green checks there. It has GitHub update a branch that is behind, starts a conflict round for one that conflicts, and sends the job to the owner as `needs-human` when anything but clean base merges lies on top of the commit the round's gate passed.
_Avoid_: automerge, auto-approve

**Approval**:
The approver's recommendation that the owner merge a pull request. It never merges anything, and
with auto-merge on it is still only a recommendation. A round with a CHANGES review can't be approved. An approved job
whose branch conflicts with the base loses its approval: it goes to the builder in a conflict round, or to the owner as
`needs-human` when git can't mark the conflict.
_Avoid_: merge, sign-off

**Decision**:
The approver's file for one round, `decision-<round>.md` in the job folder, named for the round the
job reached the approver in (`decision-1.md` in round 1). Its first line is `APPROVE` or `ESCALATE`,
and the factory posts everything below that line on the PR. When something other than the approver
escalates (a blocked builder, a review still missing or malformed after the retries, a commit that
reached the branch after the gate, a closed PR), the factory writes the same round's file, and it does the
same for a review still missing or malformed in the last round. When the last round has a CHANGES review, the
approver writes the decision, and it is always `ESCALATE`. A last round where every review passes can be approved.
Each round has its own file, and an earlier round's file never counts.
_Avoid_: verdict (that word is for reviews), decision.md

**Recheck**:
The agent that reads what a finished job left open (proposed follow-ups, review notes, findings a
passing review did not ask to be fixed, and the PR tour's claims about the code) and checks each one
against the code. It reports which would block shipping, with a route for each (feedback on the job, or a
new step), and never blocks, moves or merges a job.
The owner turns it on in `config.json`.
_Avoid_: revise, second approver, follow-up report

## Dashboard

**Dashboard**:
The owner's local page that shows every job and its files. It reads the job folders through its own
server and changes one thing only: whether a finished job is archived.
_Avoid_: UI, console, monitor

**Board**:
The dashboard's main view: one column per group of stages, with a card for every job that is not
archived.
_Avoid_: kanban, grid

**Card**:
One job on the board or in the archive: its id, title, stage badges, rounds, PR status, cost, tokens
and elapsed time.
_Avoid_: tile, ticket

**Drawer**:
The panel that opens from a card and shows the job's files.
_Avoid_: modal, sidebar

**Archived job**:
A merged or rejected job that was put away, by the owner or by the factory once it is old enough, so
it leaves the board's Done column and shows only in the archive. Its stage does not change, and
unarchiving it puts it back in Done, where the factory leaves it.
_Avoid_: hidden job, deleted job, closed job

**Archive**:
The dashboard view that lists the archived jobs.
_Avoid_: history, trash

**PR status**:
What GitHub says about a job's pull request, as one word: Draft, Open, Mergeable, Conflict, Merged or
Closed. Open means GitHub has not yet said whether it merges cleanly. It is the same word on the card
and in the drawer, and it is never an instruction to the owner.
_Avoid_: merge state, merge status, mergeable flag

**Tokens**:
The input, output, cache-write and cache-read tokens a job's agents used, counted from the same
transcripts as its cost.
_Avoid_: usage

**Demo jobs**:
Real job folders of this repo that the docs' screenshots are drawn from. `capture.py` copies and
scrubs twelve of them from the owner's `factory/jobs/` into a temp folder, and only job 159 is
committed, under `docs/assets/screens/jobs/`. A redraw needs the owner's folder.
Each one shows a state that job was really in.
_Avoid_: fixtures, sample jobs, mock jobs

## Mutation review

**Mutant**:
A copy of the job's code with one small bug planted on purpose, such as a `>=` turned into `>` or a
check deleted. The mutant reviewer makes it in a scratch copy and never commits it.
_Avoid_: mutation, fault, planted bug

**Survivor**:
A mutant the tests still pass on. It shows a bug of that kind would reach the owner unnoticed, so the
review reports it as a finding.
_Avoid_: live mutant, escaped mutant

**Equivalent claim**:
The builder's written argument that a survivor can't be killed, because no input makes the mutant
behave differently from the real code. The mutant reviewer judges it in the next round, and it
stands only when the reviewer can't find such an input either.
_Avoid_: exclusion, false positive, waiver

**Branch tests**:
The list under `## Branch tests` in `build.md`. It holds each condition, error type, boundary and
default the job adds or changes in code that has tests, with the test that fails when it is flipped,
or the reason no test can tell. A line can end with a `flipped` mark, which names the change the
builder made and says the named test failed on it. The list can also hold a flipped item of another
kind, such as a computed value or text a person reads. The builder writes it. The mutant reviewer reads
it to choose where to plant, and spot-checks two of the marks. A mark is a claim, not proof, and the
route doesn't check the list. Here "branch" means a branch in the code, not the
job's git branch.
_Avoid_: coverage list, test map

**Test paths**:
The patterns that say which files of a project are tests. A job has tests when its spec lists such a
file or its branch changes one, and the mutant reviewer runs only in a job that has tests.
_Avoid_: test globs, test folders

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
The brain's part of a job's digest: the owner's rules that apply to the job and the passages of its
job context, all taken from one recorded version of the brain.
_Avoid_: brain pack, brain cache

**Digest**:
The one file a job's agents read for what comes from neither the issue nor the code: the owner's
rules that apply, the job context and the project's lessons. A script writes it, with a part for
every agent and a part for each role, and hands each agent its part, so no agent has to go and look.
_Avoid_: context pack, briefing, brief

**Leak check**:
The check that a text about to become public doesn't copy the brain. It compares runs of words, so it
catches a copy and not a paraphrase.
_Avoid_: leak scan, brain scan, privacy check

**Lesson**:
A rule a project learned from its own finished jobs. It is kept in the project, names the roles it
is for and the jobs it came from, and binds an agent only after the owner approved it. A lesson that
holds for every project is not kept here: the owner puts it in the brain.
_Avoid_: learning, gotcha, tip
