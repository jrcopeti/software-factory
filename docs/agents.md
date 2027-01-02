# Agents and skills

This page is the reference behind the stages in the README. It covers what each agent does, the
skills, what a job folder holds, every command and how the tests are laid out. It names config keys
and never their values: `factory/config.json` is the one place the values live. The owner is you,
the person who runs the factory.

A job moves through the stages below in order. `factory/bin/job` is the only writer of a job's state,
and each stage leaves one file in the job folder that the next stage reads.

## Intake

- **Runs:** `.claude/agents/intake.md`, on the model set by `models.intake`.
- **Reads:** `issue.md`, `factory/project.md` and the code.
- **Writes:** `intake.md`. Its first line is `DECISION: ACCEPT`, `DECISION: NEEDS-INFO` or
  `DECISION: REJECT`. The file also holds the job's risk and surfaces.
- **After it:** the decision is posted as an issue comment. On ACCEPT, `job route` turns the risk and
  the surfaces into the job's reviewers, through `routing` and `surface_reviewers`.

## Spec

- **Runs:** `.claude/agents/spec-writer.md`, on the model set by `models.spec-writer`.
- **Reads:** `issue.md`, `intake.md` (its Scope binds), the project docs and the code.
- **Writes:** `spec.md`. It starts with its title and holds `## Files`, `## Docs brief` and
  acceptance criteria, each tagged `[prose]` or `[build]`.
- **Stale text:** before it lists the files, the spec-writer runs `git grep` over the worktree's tracked files for each
  name the change alters, such as a command, an option, a config key or a printed message, and reads the hits. Every
  file with text the change makes false goes in `## Files`. A file on `prose_paths` also gets its Docs brief heading
  with the sentence to change, and any other file gets a requirement that names the sentence. A stale file on
  `protected_paths` is named in the PR for the owner and is not edited. Devlog entries, released changelog sections
  and the plan rows of other steps stay as written. The spec never lists an epic's `PLAN.md` or `DEVLOG.md`, or
  the root `CHANGELOG.md`, and `job advance` refuses a spec whose `## Files` lists `docs/<folder>/PLAN.md`,
  `docs/<folder>/DEVLOG.md` or the root `CHANGELOG.md`. When the search finds nothing, the spec's Assumptions
  say so and name the terms searched. Only that stale-text search is a rule in the prompt: no script or
  `job advance` checks it.
- **Brain context:** when the job has a brain pin, `spec.md` also holds a `## Brain context` section with three
  headings, in this order: `### Rules that apply`, `### Not for this job` and `### Notes`. The first two list each of
  the owner's rules files once, by path, with a reason. Notes holds one `####` heading for each note added with
  `job brain-add`. Under it, each passage that bears on the job follows a `Roles:` line that names the agents it is
  for, from builder, prose-writer, reviewer-code, reviewer-spec, reviewer-adversarial, reviewer-mutant and approver.
  Every line of a passage starts with `> `. A heading with nothing under it says `None.`
- **After it:** `job owners` sorts the files of `## Files` into prose and build owners. `job next` and `job advance`
  refuse a spec whose Brain context breaks this shape: a missing or repeated heading, a rules file listed twice or not
  at all, a note without its heading, an unknown role, an empty passage, a line that fits no part of the shape, a code
  fence inside the section or a second section. Only a `## Requirements` heading may follow the Brain context: any
  other `##` heading that ends the section is refused, and so is a spec with more than one `## Requirements` heading.
  A line that fits no part of the shape is named by its line number and its text is never repeated. A missing or
  repeated heading is named by the heading. They also refuse a spec that has the section when the
  job has no brain pin. The spec-writer then rewrites it. When `job.json` has a malformed brain pin, or the config has
  lost `brain.rules` or `brain.index`, `job next` fails with a message for the owner and does not send the job to the
  spec-writer. For a malformed pin, the message tells the owner to repair it in `job.json` or to delete the `brain`
  key to run the job without the brain. Once the Spec check passes, the move to build writes `digest.md`. When the
  brain can't be read at the job's pinned commit, or a rule is in neither that commit nor the live brain, `job advance`
  refuses the move with a message for the owner and does not send the job back to the spec-writer. The message names the
  pinned commit and two repairs: make the commit, and any file it names, readable in the brain again, or delete the
  `brain` key from `job.json` to run the job without the brain. A script uses the roles to place each passage in
  `digest.md`. Seven agents read the digest: the builder, the prose-writer, reviewer-code, reviewer-spec,
  reviewer-adversarial, reviewer-mutant and the approver. Intake, recheck, the conflict-resolver, the security, UI
  and UX reviewers, and the PR-body and tour agents never read it.

## Build

- **Runs:** `.claude/agents/builder.md`, on the model set by `models.builder`.
- **Reads:** `spec.md`, and `digest.md` when the job has one. It works in the job's worktree.
- **Writes:** commits, `build.md` and `bookkeeping.md`. The first line of `build.md` is `STATUS: READY` or
  `STATUS: BLOCKED`. `bookkeeping.md` holds the devlog entry and the changelog lines that `job close-out`
  records after the merge. The builder writes it at the end of round 1. In a later round it also adds what the
  earlier reviews found and the builder fixed, and what the owner's feedback asked for. The entry's format is in the
  [Devlog section of the conventions](../factory/conventions.md#devlog). It never edits an epic's `PLAN.md` or `DEVLOG.md`, or the root `CHANGELOG.md`. The
  builder opens the draft PR with `job open-pr` after its first push.
- **Bookkeeping check:** for a job that builds a branch, `job next` and `job advance` refuse to leave
  `build` when `bookkeeping.md` is missing or misshapen, when an item under Changelog links to a pull
  request (write `#<n>` instead), when the Devlog is `None.` for an epic step, when a Devlog item of an epic step
  doesn't start with a bold label ending in a period, when that Devlog has no `**Checks.**` item, or when the
  round's commits change one of those three shared files. The order of the items and the other labels aren't checked. Files a base merge brought in and edits from earlier rounds don't
  count. A job with no build files is not checked.
- **Notes:** the builder never edits a file in `prose_paths`. It passes the facts a prose file needs
  to the prose-writer with `job brief-add`. It never merges, rebases onto or cherry-picks from
  the base, and any such commit in a round is refused: only `job` brings the base in. When its prompt names
  files with conflict markers, it resolves them by editing before other work. Once the branch holds a merge of the base that
  conflicted, `job` looks for markers in every file the branch changed, also one renamed since, and the round can't leave
  build while a marker is left. A file the branch changed that holds a line like git's markers on purpose also keeps the round in build. For a `prose_paths` file with markers it writes the base's version, which its prompt points to in the
  merged base commit, and passes the branch's facts on with `job brief-add`. When the branch renamed
  the file, the base's text goes under the new name. A `prose_paths` file git merged by itself beside a conflict is
  already in the conflict merge, so it leaves that file alone. When it needs something from the base and its
  prompt names no conflict, it writes `STATUS: BLOCKED` and names it. A builder that writes `STATUS: BLOCKED` first leaves the worktree clean and
  the branch pushed, because `job feedback` refuses uncommitted changes to tracked files. The one exception:
  when its push is rejected because origin has commits the worktree lacks, it doesn't take them in. It
  leaves its commits unpushed and writes `STATUS: BLOCKED`.
- **No-change round:** a round the owner's feedback started may end with no commit when nothing needs one.
  The builder gives a reason for each feedback item under `## No change`. Without a `### Round <N>` entry
  under `## Log`, `job next` and `job advance` refuse the round and name the missing entry. The acceptance
  criteria, the gate and the reviewers still apply. A round a review started can't use the section.
- **Review round with no commit:** a round a review started may also end with no commit when `build.md` is
  `STATUS: READY` and was written this round, and each review at CHANGES is one of two. One is the code review, when
  every finding names `bookkeeping.md` and the builder rewrote that file this round. The other is the mutant review,
  when equivalent claims answer every finding. The gate runs, then the spec reviewer and each reviewer that asked for
  changes. Any other review at CHANGES keeps the round in `build`.
- **Branch tests:** `build.md` has a `## Branch tests` list. For each condition, error type, boundary
  number and default or config value the job adds or changes in code that has tests, it names the test
  that fails when that item is flipped, or gives the reason no test can tell. It says `None.` when
  there is nothing to list or the project has no tests. A later round keeps the list and adds its own
  lines. It corrects each line number or test name that changed and drops an item no longer in the
  diff. No script reads the list, so `job advance` doesn't check it.
  The builder also flips the items it is least sure of, at most `mutant.max_mutants` a round, and
  none when it is sure of every test. Flips happen in a scratch worktree, `.worktrees/<job-id>-flips`,
  made after the round's commit and removed before the builder hands back. A flip is never committed,
  and `job` removes a leftover worktree when the job ends. Before the first flip in a file, the builder
  runs the project's fresh-checkout setup in that worktree when the tests need it, and runs the covering
  tests there on the unflipped code. While they fail, it flips nothing in that file. A flipped item whose test failed ends with
  `, flipped: <the change made>`. The list can also hold a flipped item of another kind: a computed
  value, a call that changes the output, text a person reads or a markup attribute. A later round
  drops the mark from a line whose code or test changed.

## Prose

- **Runs:** `.claude/agents/prose-writer.md`, on the model set by `models.prose-writer`. It runs only
  in a round with prose work.
- **Reads:** the spec's Docs brief, `brief-add.md`, and `digest.md` when the job has one.
- **Writes:** the prose files, with the humanizer skill, and `prose.md`. Its first line is
  `STATUS: READY` or `STATUS: BLOCKED`.
- **Notes:** a job with no build files gets its PR when it leaves prose. When a check refuses the spec's
  title, the job goes to `needs-human` with no PR. The owner changes the first line of `spec.md` and
  gives feedback, and the next round runs the prose stage again, which opens the PR. The public comment
  says that the title copies a brain file and does not name the file. The local output of `job advance`
  names it.

## Gate

- **Runs:** `factory/bin/gate`, a script with no agent and no model.
- **Does:** runs `factory/checks.sh` in the job's worktree and writes `round-<N>/checks.md`. Its first
  line is `GATE: PASS` or `GATE: FAIL`. When a brain is set, its leak check also reads the job's
  `bookkeeping.md`, and `checks.md` names the file on a match.
- **After a FAIL:** a fix pass in the same round, by the builder or the prose-writer. After
  `max_fix_passes` passes the job goes to `needs-human`.

## Review

The reviewers run in parallel, and the orchestrator waits for all of them. Each one writes
`round-<N>/review-<r>.md`, whose first line is `VERDICT: PASS` or `VERDICT: CHANGES`. The model of
each reviewer comes from `routing`, by the job's risk, and from `surface_reviewers`, by its surface.
`job next` names each round's reviewers: all of them in round 1, and fewer in a later round that
changed only prose.

A finding tagged `[build]` goes back to the builder. Only a `[prose]` finding goes to the
prose-writer. At the round limit (the last round `max_rounds` allows) a CHANGES review gets no
next round: `job next` names the approver, which always escalates (see [Approve](#approve)).

- **Code**, `.claude/agents/reviewer-code.md`: always runs. It checks the branch against the repo's
  documented standards. It reads `digest.md`, and it is the only reviewer that fails a branch for breaking
  one of the owner's rules. Its finding points at the rule's heading in the digest. It also reads
  `bookkeeping.md`. A statement the branch doesn't support, or a change users need to know that the
  Changelog leaves out, goes back to the builder. From round 2 on it reads every review of the earlier rounds as
  claims to check. For an epic step, a Devlog that leaves out a fixed finding also goes back to the builder. A fix
  needs no item when it is pure wording or formatting, a fix to `bookkeeping.md` itself, or a fix by the prose-writer.
- **Spec**, `.claude/agents/reviewer-spec.md`: always runs. It checks the branch against the spec. In a
  round started by the owner's feedback where `build.md` has a `## No change` section and a
  `### Round <N>` log entry, it also judges each reason against the feedback, whoever committed. A
  reason that doesn't hold goes back to the builder.
- **Adversarial**, `.claude/agents/reviewer-adversarial.md`: always runs. It starts with a clean
  context and tries to break the branch, proving each finding with a failing test where it can.
- **Mutant**, `.claude/agents/reviewer-mutant.md`: runs when `routing` lists it for the job's risk,
  and only in a job with tests. It plants mutants in the code the branch changed to see whether the
  tests notice.
  In code that has tests, it reads the `## Branch tests` list before it plants, and plants in four
  groups, in order: what the list leaves out or gives a reason for, two marked items as a spot check
  with the change each mark names, listed items with no mark, and other changed code. All four count
  against the limit. The list is a claim, not proof: a listed test that still passes on its flip is a
  finding only when no other covering test fails. When another test kills the flip, the wrong test
  name is only a note. A missing or thin list is only a note. A marked item that survives the change
  its mark names is a finding, and the reviewer ignores the marks for the rest of that round. It never
  spot-checks a mark in a prompt or a Markdown file, because it never plants a mutant there. It takes
  another marked item instead and names the mark it passed over in its Notes. In a
  later run it spot-checks only lines changed since its last review.
- **Security**, `.claude/agents/reviewer-security.md`: runs when intake marks the security surface.
  It looks for security problems in the change.
- **UX**, `.claude/agents/reviewer-ux.md`: runs only with a frontend and the ui surface. It checks
  flows, states, copy and accessibility, using the page like a visitor.
- **UI**, `.claude/agents/reviewer-ui.md`: runs under the same condition as UX. It checks that the
  change matches the existing visual design.

The spec, adversarial and mutant reviewers also read `digest.md` and use it for their own judgment: they raise
no finding for a broken rule. The security, UX and UI reviewers never read it.

## Approve

- **Runs:** `.claude/agents/approver.md`, on the model set by `models.approver`.
- **Reads:** the spec, the gate result, the reviews, and `digest.md` when the job has one. At the round
  limit it also reads every round's reviews and the Log in `build.md`. It uses the digest for its own judgment
  and does not escalate for a broken rule alone.
- **Writes:** `decision-<N>.md`. Its first line is `APPROVE` or `ESCALATE`, and the factory posts
  the whole file as a PR comment.
- **After it:** APPROVE marks the PR ready and adds the approved label. ESCALATE marks it ready and
  parks the job in `needs-human`. A branch that touches `protected_paths` or `escalate_paths` is
  always escalated. At the round limit the approver always escalates when that round has a CHANGES
  review, and `job advance` refuses `approved` while a review of the round says CHANGES. A last round
  where every review passes can be approved.
- **At the round limit:** `## For the human` in the decision names each reviewer still at CHANGES and
  the rounds in which it asked for changes. It says whether an earlier fix caused each open
  finding. When one reviewer's findings follow from each other over two rounds or more, it
  proposes what to cut. The approver proposes and the owner decides.

## PR extras

Three more steps run after the decision. None of them blocks the job.

- **PR body** runs on a general-purpose agent with the `pr-body` skill, on the model set by
  `pr_body.model`, when `pr_body.enabled` is on. It writes `pr-body.md`, and `job pr-body` posts it
  once the leak, secret and private-value checks pass.
- **Tour** runs on a general-purpose agent with the outside `pr-tour` skill, on the model set by
  `pr_tour.model`, when the PR changes more than `pr_tour.when_files_over` files. It writes the
  `pr-tour/` folder.
- **Recheck** is `.claude/agents/recheck.md`, on the model set by `recheck.model`, when
  `recheck.enabled` is on. It runs last and writes `recheck.md` for the owner: the open items that would block
  shipping, each with a route (feedback on this job, or a new step), and the ones to skip. It never decides or
  moves the job. [ADR 15](adr/0015-recheck-reports-and-never-decides.md)
  gives the reasons.

## Merge

No agent and no model. By default the owner merges the PR on GitHub, and `job queue` then moves the
job to `merged`. `job close-out` does the same for each unfinished job whose PR is merged on GitHub. When `auto_merge.enabled` is on, only `job merge` merges, and only a safe PR. See
[ADR 4](adr/0004-only-the-owner-merges.md) and [ADR 6](adr/0006-auto-merge-is-opt-in.md).

`job merge` runs no gate and pushes nothing. It checks `protected_paths` and `escalate_paths` before it does
anything else with the branch, and again after it takes in GitHub's merges of the base, because a base that renamed
a file moves the branch's change of it to the new path. A match refuses and leaves the job `approved`. It counts the
PR's checks only when GitHub reports them for the branch's commit on origin: checks still reported for an earlier
commit, as they can be just after an update, count as not green yet. After these checks, it goes in this order:

1. It takes in the clean base merges that only origin's branch has, such as GitHub's. Any other commit only origin
   has is refused, and the job stays `approved`.
2. When the branch is behind the base and conflicts with it, `job merge` starts the same conflict round as
   `job advance <job> build` and refuses. A conflict git can't mark goes to `needs-human` instead.
3. When the branch is behind and doesn't conflict, it refuses, leaving the job `approved`, if HEAD isn't the branch's commit on origin. Otherwise
   it runs `gh pr update-branch` and refuses until the checks on the updated branch are green. A failed update
   leaves the job `approved`.
4. Once the branch holds the newest base, the reviewed-commit rule applies: the round's `checks.md` must say
   `GATE: PASS` for a commit that is HEAD or an ancestor of it, with only clean base merges on top. A job that
   fails this goes to `needs-human`, the reason is in `decision-<N>.md`, and the owner's feedback starts a round
   in which every reviewer runs.
5. It merges only when HEAD is the branch's commit on origin, which it checks again here, and the checks are green.

## Sync-base

`job sync-base` merges the base branch into a job's branch, gates it and pushes it. It never merges
the PR. `job sync-base` takes a job in `approved` or
`needs-human`. No step of a factory run calls it.

When an approved PR conflicts with the base, `job advance <job> build` needs no feedback. It fetches the base, commits
the conflict merge and doesn't push it, then starts a round with a fresh round limit. The PR gets a comment headed
`### Factory: conflict round`. The command is refused when the branch doesn't conflict. A try that failed on GitHub is
kept, and the next try starts on its merge. A conflict git can't mark moves the approved job to `needs-human`, with
no round and one comment headed `### Factory: conflict for the owner`. `job merge` makes the same move that
`job advance <job> build` makes for an approved job. Every other failure leaves the job approved. A
`needs-human` job waits for feedback, which starts the round that resolves the conflict. No step of a factory run records a new small conflict: only `job sync-base` run by hand does.

`job feedback` doesn't need a sync first. Before it starts a round, it takes in the clean base merges that
GitHub made, merges the newest base and pushes the result when origin has the branch. A job with no
branch on origin keeps the merge in its worktree. It runs no gate. When the merge moved the branch, every routed reviewer runs in
the round, also for prose-only work. When the branch already had the newest base, no merge is made and the
usual smaller pick can apply. It refuses a merge that fails with no conflict, for example when an
untracked file is in the way.

`job feedback` takes in a clean base merge made on GitHub only when the worktree has no unpushed commits.
It refuses, and starts no round, for uncommitted changes to tracked files, for any other commit that only
origin has, and for a failed push, which puts the branch back. For a commit from origin it prints the
command that takes it in. `git merge --ff-only` does it when the worktree is only behind. When the worktree
also has commits that aren't on origin, the command is a merge of origin's branch plus a push, which keeps
both sides. When an earlier try left conflict markers in the worktree, the refusal names every such file and
prints the merge and the push as two separate commands. While any file still holds markers, don't push: try
again, and the next round's builder resolves them. Once you have resolved and committed them all, run the
printed push, then try again.

When the merge conflicts, `job feedback` commits it with git's conflict markers and doesn't push it. The round
starts on that commit, every routed reviewer runs, and the builder resolves the markers of that conflict merge before its other work.
All-`[prose]` feedback goes to the builder then. A conflict git can't mark, because the file is binary, one
side deleted it or the two sides renamed it to different names, starts no round: the command refuses, names the files and prints the command that
merges the base in the worktree. Resolve, commit, push and send the feedback again. A conflict merge a refused
try left behind is kept and the next feedback starts on it. While its markers are unresolved, in any file the branch changed, also one renamed since, `job feedback`
pushes no merge made on top of it. A builder blocked on something from the
base, or on commits only origin has, writes `STATUS: BLOCKED`, and the owner's feedback starts a new round at the new head.

A `job sync-base` run differs: it refuses uncommitted changes to tracked files, every commit only origin has
(GitHub's clean base merges too) and local unpushed commits, settles some conflicts by script, and then gates
the merge. A failed push undoes the merge and keeps the job's stage, unless
origin already holds the merge: then the merge stays. A clash the script can't settle puts the branch back and sends the job to the owner. A failed gate
does so only for an `approved` job. For a `needs-human` job the merge stays and is pushed,
`job sync-base` exits 0 and prints `<job-id>: pushed <short sha> to <branch> with a failing gate: see round-<N>/checks.md`,
and the stage doesn't change. A gate that crashes and gives no FAIL
verdict for the merge still undoes it. When the next round starts at that merge, the first prompt of
the builder and of the prose-writer includes `The gate failed on the commit this round began at: read
round-<N-1>/checks.md and checks.log, and fix what is yours to fix.` Fix-pass prompts never have it,
and a round that starts after a script merge doesn't either, since it doesn't begin at the commit that failed.
A PR that holds such a merge must not be merged until a round has fixed it. `job merge` never pushes
a failing merge. When code was pushed after the round's gate, the sync's own gate makes that code look
reviewed, so don't run `job sync-base` on a branch with such commits.

A job with no PR can't be synced, but its feedback is enough: the round starts on the newest base, and the
merge stays in the worktree when the branch isn't on origin.

On a small conflict of an `approved` job the command exits with a `SMALL-CONFLICT` line. The
resolver is for `approved` jobs only. Then `.claude/agents/conflict-resolver.md`,
on the model set by `conflicts.model`, makes one merge commit and writes `resolver-<k>.md`.
`job resolve-check` checks that commit, gates it, pushes it and sends it to review. When the
resolver fixed a public prose file, the job goes to prose instead.

## Close-out

`job close-out` records merged jobs. For each one it marks the plan row `done <date> (#<pr>)`, appends the
devlog entry and adds the changelog lines. It writes the jobs oldest merge first, and the newest merge ends up
on top in Added, Changed and Fixed. It first moves to `merged` each unfinished job whose pull request is merged
on GitHub. Where an item goes and how its link is written is in the
[Changelog section of the conventions](../factory/conventions.md#changelog).

The text comes from `bookkeeping.md` in the job's folder, which a script reads in a fixed shape. The
builder writes that file.

Close-out is not a job. It has no issue, agent, model, gate or review. The owner merges its pull request,
and `job merge` never does ([ADR 17](adr/0017-jobs-dont-write-shared-records.md)).

The command prints one line for each job it will write (`record`) and for each job it won't (`warn`, with
the reason), and the others go on. A job that is already recorded prints nothing. One `skip` line per run
says no changelog line is written, because `CHANGELOG.md` has no `## Unreleased` section, is missing or
isn't UTF-8. With nothing to record, it prints `close-out: nothing to record`.

- `--yes` works in `.worktrees/close-out` on a `chore/close-out-<date>` branch. It refuses while another
  close-out pull request is open, or when an open pull request that isn't a job's changes the same file.
- `--here` refuses on the base branch, on uncommitted changes in a file it would write, and while a
  close-out pull request is open.
- The leak check, gitleaks and the private-values check run on the added text first. A match writes nothing.

## Skills

The skills live in `.claude/skills/`.

| Skill | Who runs it | When |
| --- | --- | --- |
| `factory` | The owner, with `/factory run`, `/factory run <n>` or `/factory <anything>` | It is the orchestrator: the session that runs it drives every job |
| `plan-epic` | The owner | To plan a whole epic and file its steps as issues. It uses `sync-issues.py` and runs on the model set by `models.plan-epic` |
| `add-step` | The owner | To add one step to an epic's plan. It uses `next-number.py` and runs on the model set by `models.add-step` |
| `pr-body` | A general-purpose agent the orchestrator spawns | At approve, to write the PR body |

Skills from outside this repo:

- `humanizer`: the prose-writer uses it to write each prose file.
- `pr-tour`: the tour agent uses it to write the reading tour.
- `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling`: `plan-epic` calls both when
  it grills the owner about a plan.

## The job folder

`factory/jobs/` is gitignored runtime state, with one folder per job id. These are the entries of a
job's folder:

- `job.json`: the job's state. Only `factory/bin/job` writes it, and the dashboard reads it.
- `issue.md`: the issue, quoted as data.
- `intake.md`: the intake agent's decision, scope, risk and surfaces.
- `spec.md`: the spec-writer's spec.
- `digest.md`: the owner's rules and note passages for the job, for a job with a brain pin only. `job advance` and
  `job feedback` write it through `factory/lib/digest.py`, when the job moves from spec to build and again at the start
  of each new round. Its first line is `DIGEST: brain <short commit>`. `## Every agent` follows, with the full text of
  each rule that applies, then one section per role with that role's passages from `spec.md`. Every heading line of a
  copied rule gets three more `#` signs, inside a code fence too, and a section with nothing under it says `None.`
  Rule text comes from the pinned commit. A pinned file that the commit lacks is read from the live brain, with a
  warning. In a later round, a brain that can't be read leaves the existing file in place and prints a warning.
  Each of the seven readers reads `## Every agent` and its own section. The line that starts each of the seven
  names `digest.md` and tells it to read `## Every agent` and the section with its own name before anything else.
  The line has this when `job.json` has a `brain` key or the job folder has a `digest.md`. `job next` adds it, and
  the orchestrator adds it when it writes a reviewer's line itself. The reviewers of a round share one line, so it
  names the readers and says that no other agent opens the file. A request to write or rewrite a report doesn't
  have it. The rules bind, and the passages are
  context. The repo's `AGENTS.md`, conventions and profile win over the digest. Without the file, the agent carries
  on and does not open the brain.
- `build.md`: the builder's `STATUS: READY` or `STATUS: BLOCKED`, with its account of the build.
- `bookkeeping.md`: the builder's devlog entry and changelog lines for `job close-out`, in a fixed shape.
- `brief-add.md`: the facts for the prose-writer. `job advance` writes it when a job moves from build
  or review to prose, and `job feedback` writes it too.
- `prose.md`: the prose-writer's `STATUS: READY` or `STATUS: BLOCKED`, with a log.
- `round-<N>/checks.md`: the gate's verdict for round N.
- `round-<N>/review-<r>.md`: one review per reviewer that `job next` names for round N.
- `decision-<N>.md`: the approver's APPROVE or ESCALATE for round N.
- `pr-body.md`: the PR body the pr-body agent wrote, posted by `job pr-body`.
- `pr-tour/`: the reading tour the tour agent wrote.
- `recheck.md`: the recheck agent's report for the owner.
- `resolver-<k>.md`: the conflict-resolver's report on a small conflict.
- `feedback-<k>.md`: the owner's feedback on a needs-human or approved job.
- `rejection.md`: the owner's reason for rejecting or benching a job.
- `events.jsonl`: one line for each move `job advance` made, with the time, kind, from, to and round.

The job's worktree is `.worktrees/<job-id>/`, on the branch `<type>/issue-<n>-<slug>`.

## Commands

The `job` commands come from the usage text at the top of `factory/bin/job`. Where a command takes a
`<job>`, you can give a job id, an issue number or a step name.

The owner runs these:

- `job feedback`: sends a needs-human or approved job back to build or prose, with your feedback as `feedback-<k>.md`. It merges the newest base first and no longer refuses a branch behind the base. All-`[prose]` feedback goes to build when the base conflicts or a file on the branch still holds conflict markers from a merge of the base.
- `job sync-base`: merges the base into an approved or needs-human job's branch, gates it and pushes it. No step of a factory run calls it.
- `job reject`: moves a needs-info or needs-human job to rejected, with your reason as `rejection.md`.
- `job archive <job>...`: marks each named merged or rejected job as archived. An unfinished job refuses the run.
- `job archive --all`: archives every merged or rejected job not archived yet.
- `job archive --older-than <days>`: archives the merged or rejected jobs that ended more than that many days ago.
- `job archive --auto`: archives the merged or rejected jobs that ended more than `dashboard.archive_after_days` days ago, and prints the count. A missing key or 0 does nothing.
- `job unarchive`: clears archived on each named job and marks it kept, so `job archive --auto` leaves it.
- `job close-out`: lists the merged jobs that no record shows yet. The orchestrator also runs it at the start and end of a run, to tell the owner how many wait.
- `job close-out --yes`: writes their plan rows, devlog entries and changelog lines in `.worktrees/close-out` and opens one pull request.
- `job close-out --here`: writes the same into the current checkout and commits nothing. `plan-epic` and `add-step` run it right after they make their branch.
- `job summary`: prints a table of jobs with issue, stage, PR, cost and time. The orchestrator also runs it at the end of a run, when nothing is queued or running.

The orchestrator runs these:

- `job queue`: tells `/factory run` what to do with each labeled issue.
- `job create`: makes a new job for an open issue with the queue label and prints the job id.
- `job advance`: moves a job to the stage `job next` picks. A stage that `next` didn't pick is refused, unless the move is exempt. `job advance <job> build` on an approved job whose branch conflicts with the base starts a conflict round.
- `job next`: prints the stage a job should be in next, what runs there and the prompt line. It changes nothing.
- `job route`: records the job's agent set from intake's risk and surfaces.
- `job sync`: refreshes reviews, gate and cost from the job's files.
- `job pr-body`: posts `pr-body.md` as the PR body, after the leak, secret and private-value checks.
- `job merge`: merges an approved PR, only when `auto_merge.enabled` is on and the PR is safe. It runs no gate and pushes nothing. A branch that is behind the base gets a conflict round or GitHub's update, and the command refuses until the checks are green. It sends the job to `needs-human` instead of merging when anything but clean base merges lies on top of the commit the round's gate passed.
- `job resolve-check`: checks the resolver's merge commit, gates and pushes it, then sends it to review or to prose.

Agents run these:

- `job brain-add`: the spec-writer records one more brain note in the job's `job.json`.
- `job owners`: runs in the spec stage and sorts the spec's `## Files` into prose and build owners.
- `job brief-add`: the builder adds one fact for a prose file, for the prose-writer. It refuses
  `docs/<folder>/PLAN.md`, `docs/<folder>/DEVLOG.md` and the root `CHANGELOG.md`, whatever `prose_paths`
  matches: the refusal says that only `job close-out` writes them and
  that the text goes in `bookkeeping.md`.
- `job open-pr <job> --title <title> --body-file <file>`: the builder opens the job's draft PR. It runs the leak check, gitleaks and the private-values check on the title and body, and refuses a branch that already has an open PR. A refusal creates nothing.

The other scripts:

- `factory/bin/gate`: the orchestrator runs it, through `job next`. See [Gate](#gate).
- `factory/bin/preflight`: the owner and the factory skill run it before a run, to check the machine can run the factory.
  - It fetches the base branch (`base_branch`) with an explicit refspec, so `origin/<base>` moves even when `remote.origin.fetch` doesn't map it.
  - It warns when the checkout is behind, has diverged or is on another branch. The warnings never fail it.
  - On the base branch with no tracked changes and only behind, the factory skill runs `git merge --ff-only refs/remotes/origin/<base>` without fetching again, then runs preflight again.
  - The factory skill stops and shows the warning when the base diverged, the checkout is on another branch or has tracked changes, the merge fails, or the second run still says behind.
  - After a fast-forward that changed anything under `.claude`, `CLAUDE.md` or `AGENTS.md`, the factory skill stops and asks for a new session, because this session loaded the old skill, agents and project instructions.
  - On a fetch-failed or can't-compare line, the factory skill goes on with the checkout as it is and shows the line.
  - `--offline` skips the fetch and the behind check but still warns on another branch.
  - With a brain set, it warns when git's hooks folder has no executable `pre-push` file that names `leak-push`, since git skips a hook that is not executable.
- `factory/bin/leak-push`: git's pre-push hook runs it. It checks the added lines and commit messages of each pushed commit for brain text and refuses the push on a copy. It refuses a push it can't check too.
- `factory/bin/dashboard`: the owner runs it to open the board. See [the dashboard](dashboard.md).
- `sync-issues.py`: the owner or `plan-epic` runs it to file and sync the issues of a plan.
- `next-number.py`: `add-step` runs it to pick the number of the next step.

## The tests

Run every check with `bash factory/checks.sh`. The gate and CI run the same checks. The unit tests go
through `tests/run.py`, one worker per CPU, and `FACTORY_TEST_JOBS` changes the count. They use a
fake `gh` from `tests/harness.py` and never touch `factory/jobs/`. The dashboard browser tests need
`agent-browser` on PATH. Install it with `npm install -g agent-browser`, then `agent-browser install`.

A new test goes in the file whose prefix says what it runs, as [ADR 12](adr/0012-tests-are-grouped-by-what-they-run.md) sets out:

- `test_stage_<stage>`: `job next` and `job advance` on a job in that stage.
- `test_cmd_<command>`: any other `job` command.
- `test_gate`, `test_preflight`, `test_leak_push`, `test_install` and `test_dashboard`: the other scripts.
- `test_config_<key>`: one `factory/config.json` key that several scripts read.
- `test_agent_<agent>` and `test_skill_<skill>`: the text of a prompt, and the scripts a skill ships.
- `test_repo_<what>`: the shape of the repo itself.

Helpers go outside test files, and no test file imports another. `tests/test_repo_agents_doc.py`
fails when this page misses an agent, a skill, a `job` command or a job-folder file.
