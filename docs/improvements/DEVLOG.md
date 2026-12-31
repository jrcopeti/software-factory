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

## 2026-12-23: IMP-2 warn when the checkout is behind the base (#488)

`factory/bin/preflight` now fetches `origin/<base>` (the `base_branch` key) and compares the local
base branch with it. It prints `warn base:` when the local base is behind, has diverged or can't be
compared, when the fetch fails or times out, and when the checkout is on another branch. None of
these lines fails preflight, and preflight never changes the checkout. The factory skill's Before
you start runs `git merge --ff-only refs/remotes/origin/<base>` and preflight again only in the
safe case, and otherwise stops and shows the owner the line.

Decided along the way:

- **The local base branch is compared, whatever branch is checked out.** So a branch line and a
  behind line can both print. The skill stops on the branch line anyway.
- **A detached HEAD counts as another branch.** Its line says "a detached HEAD".
- **A failed fetch and `--offline` both skip the comparison.** An old `origin/<base>` could ask
  for a pull that isn't needed. The branch line still prints with `--offline`.
- **A missing local or remote base ref only warns.** No base line fails preflight.
- **One git helper.** The brain's `brain_git` is now `run_git` and serves both checks, with the same
  30 second timeout and `GIT_TERMINAL_PROMPT=0`.

Learned: git's fetch error runs over several lines, so the fetch warning joins them into one. The
brain tests counted every `git fetch`, so they now leave out the base fetch in the test repo.

Round 1 reviews changed three things. The branch line reads `symbolic-ref` without `--short`,
because a tag named like the base turned `main` into `heads/main`. The fetch names its refspec, so
`origin/<base>` moves even when `remote.origin.fetch` doesn't map the base. The skill now stops when
the pull fails or the second run is still behind, and goes on with a warning after a failed fetch.

Round 2 reviews added two more. The fetch's forced update is now tested: a force-pushed origin
reads as diverged, not as a failed fetch. And a pull that changes anything under `.claude/` stops
the run, because the session already loaded the old skill and agents. The owner starts a new
session. Left open: preflight runs once per session, so a PR merged later in a long session can
leave the base behind again.

Round 4 followed the owner's feedback on the last adversarial review. The skill ran a bare
`git pull --ff-only`, which follows the branch's upstream, not the `origin/<base>` preflight
compared. With no upstream set the pull always failed, and with another upstream it fast-forwarded
unrelated work. The skill and the behind line now name `git merge --ff-only origin/<base>`, which
needs no second fetch and still sets `ORIG_HEAD`. The new-session check now covers `CLAUDE.md` and
`AGENTS.md` too, since the session loads them at start. `factory/project.md` stays out, because each
agent reads it fresh.

Round 4 reviews changed the command once more. With a local branch or tag called `origin/<base>`,
git resolves the short name to it, so the merge did nothing or brought unmerged local work into the
base. The skill and the behind line now name the full ref, `refs/remotes/origin/<base>`, and a test
with `base_branch` set to another name checks that the line fills in the configured base.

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

## 2026-12-23: smoke runs for IMP-2 and IMP-3 (#491 to #494)

Four smoke issues covered both of recheck's axes: with a tour and without one, and with a follow-up
and without one. The first run also covered preflight's base warning. Before the run the owner
fast-forwarded to #490, then merged #495 on GitHub without pulling. #495 turns `recheck.enabled` on.
That left the local base behind by commits that change only `factory/config.json`, so recheck
would run only if the skill's merge worked. To get a tour while auto-merge is on, (h) and (i) each
add a one-line file under `.claude/smoke/`, which escalates the job, and change 12 files, over
`pr_tour.when_files_over`. The jobs' issues forbade them to edit this devlog, so the owner records
the result here.

| Run | Job | PR | End | Tour | First line of `recheck.md` | Cost, time |
|---|---|---|---|---|---|---|
| (f) preflight, follow-up | 164 | #496 | merged by the factory | no | `1 follow-up, 10 skip, 4 done, 0 not judged` | $1.81, 12m |
| (g) skip | 165 | #497 | merged by the factory | no | `0 follow-up, 8 skip, 1 done, 0 not judged` | $1.32, 9m |
| (h) tour, follow-up | 166 | #498 | needs-human | 1 item | `2 follow-up, 9 skip, 6 done, 0 not judged` | $2.55, 23m |
| (i) tour, skip | 167 | #499 | needs-human | 0 items | `0 follow-up, 11 skip, 6 done, 0 not judged` | $2.50, 20m |

- **Preflight pulled the stale checkout (IMP-2).** The reflog shows
  `merge refs/remotes/origin/main: Fast-forward` to #495's merge at the start of the run, and job
  164's intake started a minute later, with no new session. The second session, for (g) to (i),
  pulled #496 the same way. Neither merge touched `.claude`, `CLAUDE.md` or `AGENTS.md`.
- **Recheck on a merged job.** (f) and (g) fetched and judged `origin/main` at the PR's merge commit.
  (f)'s one follow-up is the non-ASCII case the issue planted (`slug("Café")` gives `"caf"`), with a
  brief for `add-step`. (g)'s planted punctuation item is a SKIP with its reason. Both say in one
  line that the job has no tour.
- **Recheck on an escalated job.** (h) and (i) judged the job's branch at a fixed sha. Each recheck
  started after its tour was written: (h)'s tour was written at 21:06 and its `recheck.md` at 21:08,
  (i)'s at 21:03 and 21:04. In (h) the planted closing `##` case is a follow-up, sourced from
  `build.md`, the PR body, the decision, the spec, two reviews and the tour's one item. Recheck merged
  those sources into one item. It also found a second follow-up of its own: no test covers the rule
  that only a fence at least as long as the opening one closes it. (i)'s planted list-marker item is
  a SKIP.
- **One path is still untested: judging a tour item without a follow-up.** (i)'s tour has no items,
  so recheck had nothing from the tour to SKIP or mark DONE. It reported that correctly as
  `pr-tour/tour-499.json exists, but its items list is empty`.
- **Recheck changed nothing else.** Each job's `events.jsonl` ends at its `merged` or `needs-human`
  move, and the main checkout was clean after the run.
- **Other findings.** The mutant lens sent (f), (h) and (i) to round 2. In (f) it caught that no test
  showed underscores being removed. Recheck's SKIP 1 in (f) notes that `slug("a - , - b")` gives
  `"a--b"`, even though the docstring at `smoke/slugs.py:1` promises single hyphens.
- **Left for the owner:** close #498 and #499 without merging them.

## 2026-12-26: IMP-4 added, the factory catches up with main

- **What was added:** step 4, so main reaches a job's branch only through `job sync-base`. The factory
  runs it before `job feedback`, and it can also run at the start of a build round. The builder never
  merges or rebases the base, and the build check refuses a round that holds such a merge, with a
  message naming `sync-base`.
- **Why:** job 175 (PBP-6, PR #528) stopped in round 4. The owner's feedback asked for main's new
  logo, so the builder merged `origin/main` itself. Main brought `README.md` edits from PR #526, and
  git merged them cleanly with the job's own README edits from round 1. The build check counted the
  merge as the builder editing a prose file and refused the round. Its base-merge exception
  (`not_from_base`) leaves a file out only when HEAD still holds the base's version, and a blended
  file holds neither side's.
- **Decisions:**
  - Fixing where the merge happens beats sharpening the check. A narrower fix was on the table:
    count a file as brought in by the base when the merge's version equals a clean recomputed merge.
    The owner chose this design instead, because the builder shouldn't pull main on its own, and
    `sync-base` already settles plan, devlog and changelog clashes by script.
  - The catch-up runs before every feedback round, never before an ordinary review round, so a job
    doesn't pick up clashes halfway through.
  - In `build`, `sync-base` runs only while HEAD is still `round_head`, and then moves `round_head`
    to the merge. A clash the script can't settle goes to the owner; the resolver stays for
    `approved` jobs.
  - The plan PR's review found six gaps, all fixed in the row: a gate failure on the merge now resets
    so no unpushed merge is left; a build-stage failure reaches `needs-human` through a new exempt move;
    the build-stage sync needs a PR and a pushed branch; feedback waits for a real success, never the
    `approved, unchanged` refusal; `job feedback` itself refuses a branch behind main, so feedback given
    by hand gets the same order; and the check also catches a rebase or a cherry-pick of main. A squash
    merge of main can't be told from the builder's own edits and still meets the prose-file check.
  - Job 175's rescue is not part of the step. After the merge: reset its branch to the round-3 head
    (one force-push, with the owner's OK), run the build-stage `sync-base`, and replay the builder's
    four round-4 commits.

## 2026-12-26: IMP-4 the factory catches up with main (#532)

- **Sync.** A gate failure or a failed push on the merge now resets to the pre-merge head, for
  `job sync-base` and `job merge`. Uncommitted tracked changes stop the sync, because that reset
  would erase them.
- **Feedback.** `job feedback` fetches, and refuses a PR branch behind the base. The factory skill
  syncs first, and skips the approve steps while feedback waits for a resolver.
- **Build check.** A merge, a rebase or a cherry-pick of the base in the round is refused before the
  push check, whose message would have invited a force-push. In round 1 a rebase keeps `round_head`
  in the branch, so the check also looks for any commit of the base since the round began.
- **Tests.** Three tests merged main inside a round and expected it to pass. They now start the round
  at the merge. The tests for the changed files pass.
- **Changed by the round 1 reviews.** A push that landed but lost its reply counts as pushed. An
  empty commit isn't taken for a cherry-pick. A blocked builder leaves a clean, pushed branch, so the
  sync before feedback can start.
- **Changed by the round 2 reviews.** After a merge of main made on GitHub, `sync-base` and
  `job feedback` refuse a worktree that lacks origin's commits and print the command that takes them
  in. A job with no PR can't be synced, so a builder blocked on main there says the owner must merge
  it by hand.
- **Changed by the owner's feedback after round 3.** The commands the refusals print now work as printed.
  The hand merge for a job with no PR fetches the base first. A diverged worktree gets a merge and a
  push instead of a fast-forward that can't work. A builder that meets such commits writes
  `STATUS: BLOCKED`, and the owner takes them in before the feedback.
- **Changed by the round 4 reviews.** For a job with no PR, the printed hand merge also takes in
  origin's branch, so a merge the owner made on GitHub no longer blocks every later round.
- **Changed by the round 5 reviews.** The sync's gate rewrites the round's `checks.md`, which hid code
  pushed during review from the next round's reviewer pick. A sync now records that round as
  `unreviewed` in `job.json`, and the next round runs every reviewer.
- **Changed by the owner's feedback after round 6.** The sync saves `unreviewed` before its gate runs, not
  after its push, so a dropped connection or a killed process can't lose it. If the merge is undone, the
  mark stays and the next round runs more reviewers than it needs.
- **2026-12-27, removed by the owner's feedback after round 9.** The step's build-stage sync, where
  `sync-base` also took a `build` job, was built and then removed: no step of the factory ran it, a builder
  that needs the base reaches the same sync through `STATUS: BLOCKED`, and the findings of rounds 7 to 9
  all came from it. `sync-base` takes only an `approved` or `needs-human` job.

## 2026-12-28: IMP-5 to IMP-7 added, and the IMP-4 row corrected

- **What was added:** three steps that came out of IMP-4's job (job 177, #532) and the rescue of job
  175 (#528). IMP-5: a `needs-human` job whose base merge fails the gate keeps the merge, so feedback
  reaches it. IMP-6: `job merge` refuses commits no gate or reviewer saw. IMP-7: a feedback round can
  end with no commit.
- **The IMP-4 row now says what #532 built.** It still described the sync of a `build` job, which
  the owner's feedback removed after round 9. Its two Docs to update rows and its Needs the owner
  line are corrected too.
- **How job 175 was rescued.** Not by the route the 2026-12-26 entry planned, which used the removed
  build-stage sync and a force-push. The builder wrote `STATUS: BLOCKED`, the job went to
  `needs-human`, and `job sync-base` then failed its gate: the README still linked to three pictures
  the builder had renamed or deleted, and the prose-writer that fixes them runs only after feedback.
  With the owner's OK the orchestrator made one commit on the job's branch that fixed the three
  links. After that the sync passed, the feedback went in, and #528 merged. Nothing was force-pushed.
- **Two loops showed up in that rescue.** The sync loop: `job feedback` needs a synced branch, the
  sync needs a passing gate, and the gate needed a fix that only the next round could make. The
  no-commit loop: feedback that asks for no code change can't leave `build`, because the route waits
  for a commit. IMP-5 and IMP-7 remove them.
- **Decisions from the grill:**
  - IMP-5 pushes the merge on any gate failure of a `needs-human` job. A narrower rule was agreed
    first: push only when the branch already failed before the merge. It left one case stuck, where
    the branch and the base each pass alone and fail together, and only an agent working on top of
    the merge can fix that.
  - An `approved` job keeps the strict rule, so `job merge` never pushes a failing merge.
  - The next agent is told about the failed gate from the round's `checks.md`. No key is added to
    `job.json`, because the keys saved around the sync caused most of job 177's review rounds.
  - Feedback keeps its routing. All-`[prose]` feedback still goes to the prose-writer: job 175's
    failure was in `README.md`, which the builder may not edit.
  - IMP-6 moves the job to `needs-human` and doesn't leave it `approved`, so the reason is written
    down and the next round runs every reviewer.
  - IMP-7 applies only to a round started by feedback, and needs a reason under `## No change`. This
    reverses the mutant workflow's rule for feedback rounds. A READY `build.md` alone was rejected,
    because a builder could skip feedback by rewriting the file.
  - The build order is IMP-5, IMP-7, IMP-6, one job at a time.
  - Not planned: the comment a sync never posts when it is killed right after its push. The two
    follow-ups from job 175's own recheck belong to the public-prose plan.
- **Glossary:** No-change round, in this plan's PR.
- **The plan PR's review found eight gaps, all fixed in the rows:**
  - IMP-5 pushes only on a real FAIL, where `checks.md` names the merge. A gate that crashes still
    undoes the merge.
  - The failed-gate sentence goes to the builder's and the prose-writer's first prompt, not only to
    whichever runs first. With a BLOCKED `build.md`, as job 175 had, feedback goes to the builder,
    and the prose-writer would never have been told.
  - `fix_pin` leaves out the files a base merge brought in. Otherwise a failure in a prose file is
    pinned on the builder after a pushed failing merge.
  - A sync run for a conflict, with no feedback waiting, also pushes a failing merge. The skill now
    tells the owner not to merge that PR.
  - Feedback on an `approved` job whose sync fails the gate is sent after a second sync, now that
    the job is `needs-human`.
  - IMP-6 doesn't refuse after a sync whose push failed, where `checks.md` names the undone merge,
    or while a resolver's merge waits for `job resolve-check`.
  - IMP-6 and IMP-7 are filed without the queue label, so the build order doesn't rest on the owner
    remembering it.

## 2026-12-28: IMP-6 and IMP-7 get the queue label

- **What changed:** the issues for IMP-6 (#535) and IMP-7 (#536) were filed without the queue label,
  to hold them back until IMP-5 was merged. The owner corrected that: an issue without the label is
  only for a step the factory never builds. Both now have the label.
- **The order** IMP-5, IMP-7, IMP-6 is kept by the owner, who starts each job with `/factory run <n>`.

## 2026-12-28: IMP-8 and IMP-9 added, from the follow-up triage

- **Why:** the owner had every open follow-up from the dashboard jobs and from job 175 checked
  against the code. Two fit no epic: the copied `flat()` helper and the reviewers' dashboard ports.
  The dashboard's own follow-ups became DSB-15 and job 175's became PBP-7.
- **IMP-8:** four test files each define `flat()`. Three join on single spaces and strip the ends;
  the one in `tests/test_agent_reviewers.py` uses `re.sub` and keeps a space at either end. The
  shared one strips.
- **IMP-9, what was found:** `factory/bin/dashboard` takes only a project path. Job 151's ux
  reviewer was given 6611 and its dashboard came up inside 8000 to 8999, on a port from the temp
  folder's hash. The reviewers' prompts say to stop the server by `lsof` on their port, which then
  prints nothing. The follow-up as written said a port outside the range is read as an offset into
  it; that is wrong, since no port is read at all.
- **IMP-9, decided:** a `--port` option that binds exactly that port and exits when it is taken,
  and the fixture recipe in `factory/project.md` passes the agent's port. No prompt and no skill
  text changes, so the step doesn't wait for IMP-5 to IMP-7. It does share two files with DSB-15.
- **Not planned:** recheck in `docs/threat-model.md` (it has the reviewers' tools and adds no new
  exposure, and the public-prose plan keeps the threat model's rewrite open), and the meaning of
  `<base>` in the builder's and prose-writer's prompts (the prose-writer's says where it comes
  from, and the builder gets it in its header).
- **The plan PR's review found two gaps, fixed in the rows:** the diff and `same_tests.py` checks
  read the branch's own changes, so another merge can't fail them. The recipe never stops a server
  on a taken port, since that server is someone else's, perhaps the owner's dashboard: agent ports
  reach its range near job 290, which is now under Open.

## 2026-12-28: IMP-10 added, agent ports skip the dashboard's range

- **Why:** the review of IMP-9 found that agent ports reach the dashboard's range at job 290. It
  was first left under Open, as a config value for the owner to move. The owner asked for a fix
  that holds without it, in this repo and in every project that installs the factory.
- **What was found:** no code works the ports out. The factory skill gives the sum in a sentence and
  the orchestrator does it, so there was nothing to test.
- **Decided:**
  - A `job ports` command does the sum and the skill runs it.
  - A port at or above the bottom of the dashboard's range moves up by the size of the range.
    Every port keeps its order, so no two jobs share one, and a `ports.base` above the range is
    left alone.
  - It is its own step and not a task of IMP-9, which changes no skill text and can run now.
    IMP-10 changes the skill and `factory/lib/commands.py`, as IMP-5 and IMP-6 do, so it waits for
    IMP-6.
- **Open item removed:** Agent ports meet the dashboard's range. This step closes it.
- **The review of this entry's PR found three gaps, fixed in the rows:**
  - IMP-10 names its module, `factory/lib/ports.py`, with the layer test and the manifest, because
    `commands.py` is 8 lines under its limit.
  - IMP-9's recipe stops the server by the PID it started, not by an `lsof` lookup, which can name
    a process on the same port at another address.
  - On a taken port the agent falls back to the dashboard's own port and reports it, so a server
    an earlier round left behind doesn't fail every later review.
  - Not done: a probe of other addresses before the exact bind. With the stop by PID it protects
    nothing.

## 2026-12-28: IMP-10 made simpler, a fixed range for agent ports

- **What changed:** the owner asked for a fixed range, 5000 to 5999, in place of the `job ports`
  command and its jump over the dashboard's range. The row is rewritten before any issue was filed.
- **The rule now:** the builder's port is `ports.base + (ports.step * n) mod 1000`, with the two
  reviewers on the next two. The template ships `ports.base` 5000, and the owner sets it in this
  repo's protected config.
- **The cost:** jobs 100 apart share ports. They clash only when both serve a page at the same
  time, and then IMP-9's recipe serves on the dashboard's own port and reports it.
- **Gone with the command:** `factory/lib/ports.py`, the layer-test and manifest entries, and the
  docs rows for a new `job` command. The step now changes the skill, the template and tests.
- **The review of the simpler row found five gaps, fixed in the rows:**
  - Port 5000 is held by macOS AirPlay, and every job number that is a multiple of 100 would have
    got it. The rule is now `ports.base + ports.step * (1 + n mod 99)`, which never gives the first
    `ports.step` ports. Jobs 99 apart share ports, not 100.
  - With shared ports the prompts' `lsof` lookup could stop another job's server. IMP-10 now
    changes the builder's and the two reviewers' prompts to stop the PID they started.
  - IMP-10 also waits for IMP-9, whose serve steps it points at.
  - The rule stays inside the range only for a `ports.step` from 3 to 10, which the row and the
    docs now say and the template test checks.
  - IMP-9's recipe kept its PID in a shell variable, gone by the agent's next command. It writes
    the PID to a file in the temp folder.

## 2026-12-28: IMP-10 rewritten again, the owner's range and a preflight warning

- **What changed:** the owner asked that `ports.base` stay theirs to set, with no shipped change,
  and that preflight say when the range holds a taken port. The row is rewritten before any issue
  was filed.
- **Gone:** the template's base of 5000, the request to edit this repo's config, the allow-list
  task, and the rule that skipped the first ports for AirPlay. With the owner's base of 5100 the
  range is 5100 to 6099.
- **Kept:** the wrap inside 1000 ports, the three prompts that stop a server by the PID they
  started, and the order after IMP-6 and IMP-9.
- **Added:** three preflight warnings, none of which fails it: a taken port in the range, a
  `ports.step` that lets a port leave the range, and a range that overlaps the dashboard's.
- **Calls made:** the port check is a function of a first port and a count, so its tests hold
  three ports and never scan a thousand beside other test workers. It is skipped with `--planning`,
  since planning starts no agent.

## 2026-12-28: IMP-10 loses its preflight warning

- **What changed:** the owner pointed out that an agent which takes the next free port needs no
  preflight check. The three `warn ports:` lines are out of the row, with their tests and the
  README row. The row is still unfiled.
- **Why it holds:** the fallback acts when the port is needed, and a preflight scan only says what
  was busy a while before. The step now changes no file under `factory/bin/` or `factory/lib/`.
- **Left unchecked on purpose:** a `ports.step` that doesn't divide 1000, and a range the owner
  sets across the dashboard's. The template's README says what the step must be.
- **Not reviewed:** the owner stopped the review of the entry before this one, and none ran on
  this one.

## 2026-12-28: IMP-5 feedback reaches a job whose sync fails the gate (#544)

- **Sync.** A gate FAIL on the merge of a `needs-human` job keeps the merge and pushes it. `job sync-base`
  exits 0 and prints one line with `failing gate` and the round's `checks.md`. FAIL is read from that file,
  for the merge commit itself, so a gate that crashed still undoes the merge. An `approved` job stays strict.
- **Prompts.** When a round begins at a commit that failed the gate of the round before, the builder's and
  the prose-writer's first prompts name the failed files. This is worked out from `checks.md` and
  `round_head`, with no saved flag.
- **Pin.** `fix_pin` leaves out the files that only the base merge changed. A file the branch changed too
  still counts, even when the merge left it at the base's version.
- **Skill.** The feedback is sent after such a sync. An `approved` job whose sync failed its gate gets one
  more `sync-base` while feedback waits. With none waiting, the owner is told not to merge the PR yet.
- **Tests.** The one test that pinned the old behaviour is replaced. The first version of the test for a
  file changed on both sides passed without the rule it covers, so its base now makes the branch's change
  too. The tests for the changed files pass.

## 2026-12-28: IMP-5a names a gate crash on a base merge (#550)

- **Why:** the recheck of IMP-5's job found that a gate crash on an `approved` job's merge told the owner to read
  a `checks.md` that was missing or belonged to an older commit. The job already went to the owner; only the
  message was wrong.
- **Printed, not posted:** the text given to `hand_to_owner` becomes a PR comment, and a gate traceback holds home
  paths. The code review and an adversarial review both caught the first version posting it. The exit code is printed
  too, since a killed gate leaves no error text.
- **No second sync:** `conflicts.md` now says a crash on an `approved` job goes to the owner, with no retry.
- **By hand:** the fix is a few lines, so it was built in the owner's session and its row was written after it.
- **Not done:** keeping the job `approved` after a crash. It changes behaviour for a case with no known
  occurrence, so the owner chose the message alone.
- **Docs:** the recheck's two other findings are in the same PR: the README's link to the Sync-base section and
  the glossary's loose sentences. The README also asks for a required CI check on the base branch, because a
  `needs-human` job's PR can hold a merge that failed the gate.

## 2026-12-29: six steps from a review of the last 60 jobs (IMP-11 to IMP-16)

- **Why:** the owner asked how the factory could learn from its own jobs. A review by hand of jobs 119 to 179
  read every review that asked for changes, the owner's feedback and the gate's results: 44 of the 60 jobs
  needed changes, 87 rounds in all. The mutant and the adversarial reviewer each asked 58 times. The gate
  failed 10 times in 175 runs, so no step is about the checks.
- **Twelve lessons, eleven accepted.** The owner dropped a lint on docstring length. Two lessons hold for
  any project and are kept outside this repo. The other nine became these six steps.
- **Where each went:** a prompt change with something to hold it to (IMP-11, IMP-12, IMP-13), a check
  (IMP-14), the project's profile (IMP-15) and code (IMP-16).
- **Asked of the owner:** who judges a job at the round limit (the approver, not a count by the script),
  and how strong the builder's rule is (a rule and a list in `build.md`).
- **Found while writing the rows:** the plan marker comes from issue text, so IMP-14 takes only a
  `docs/<folder>/PLAN.md` path from it. And 11 Unreleased changelog entries have no PR link, so a check of
  those links is under Open and not in IMP-14.
- **The code review of this plan found six problems, all fixed in the rows.** IMP-14 first also checked
  commit types. A wrong type is already pushed when the check runs, both prompts forbid a force-push, and
  the prose-writer commits as `docs` on every branch, so the owner dropped that check. IMP-14's row check
  would have skipped round 1, where `job.json` has no PR yet. IMP-12's prompt was lost when the approver
  started from the `approve` stage. IMP-16 said nothing changes, while it makes the store stricter and
  must leave a missing file's error alone.
- **Not planned:** a recurring step that collects lessons, and a severity bar for the adversarial
  reviewer. Both are under Open.


## 2026-12-28: IMP-7 a feedback round can end with no code change (#551)

- **Route.** A round started by the owner's feedback leaves build with no commit when its READY `build.md`, written
  in that round, gives a reason under `## No change`. Fenced text, an empty section and a bare `None.` don't count.
- **Unchanged.** The ticked criteria, the pushed branch, the gate and the reviewers still apply. A round started by
  a review still needs a commit, or equivalent claims.
- **Prompts.** The builder answers each feedback item with its reason. The spec reviewer judges each reason against
  the feedback, and one that doesn't hold is a `[build]` finding.
- **Tests.** The route tests drive `job next` and `job advance` for each case, and two test classes pin the prompt
  rules. The tests for the changed files pass.
- **Round 1 reviews.** A fix pass keeps the section, and the spec reviewer still judges it after the fix's commit.
  A `[prose]` item counts as answered when the builder says it was passed on. When a review only wants a missing
  answer, the builder blocks and the owner's feedback starts the round, since a review round needs a commit.
- **Round 2 reviews.** A failure of the gate that the round began at is fixed and committed with the section kept, as
  in a fix pass. The spec reviewer skips a section from an earlier round, which stays in `build.md` when feedback
  goes straight to the prose-writer.
- **Round 3 reviews.** The builder uses the section only when no earlier `[build]` finding is still open, unless the
  feedback settles it. Otherwise it fixes the finding and commits. This is a prompt rule: the owner kept the route
  as it is.
- **Round 4 reviews.** Only an open finding that needs a code change rules the section out. One that needs only an
  answer has nothing to commit, so the builder answers it in the section.
- **Round 5 reviews.** An open equivalent mutant is still answered under `## Equivalent claims`, where the mutant
  reviewer looks, with `## No change` beside it for the feedback.
- **Round 8, the owner's feedback.** The prompt rules above had grown too many for a rare case, so one rule replaces
  them: the section is only for a feedback round in which nothing needs a commit. The spec reviewer judges the
  reasons whenever the section and the round's Log entry are there. `job next` and `job advance` now refuse a
  feedback round with no commit and no Log entry. The owner accepts that a commit for a failed gate drops the reasons
  and that an equivalent mutant may cost an extra round.

## 2026-12-29: IMP-8 one flat() helper for the prompt tests (#569)

- **Helper.** The four copies of `flat()` in the prompt tests are now one function in `tests/prompt_text.py`, and the
  four test files import it.
- **The odd copy.** The one in `tests/test_agent_reviewers.py` used to keep a space at either end of the text. No
  assertion relied on it, so no expected string changed.
- **Tests.** The 94 tests in the four files pass, and `tests/same_tests.py` finds none removed or changed. The mutant
  review found that `flat()` could leave a space at the end with no test failing, so the owner allowed one new test for
  it, in `tests/test_repo_prompt_text.py`.

## 2026-12-29: IMP-9 the dashboard takes the port an agent was given (#572)

- **Option.** `factory/bin/dashboard --port <n>` binds that port through `bind_exact`, beside `bind` in
  `factory/lib/dashboard_server.py`, or exits 1 with `dashboard: port <n> is taken`. A bad value or another form,
  such as `--port=6611`, exits 1 with the usage line. Without `--port` the URL is the same as before.
- **Order.** The PR status refresh now starts after the port is bound, so a refused launch never calls `gh`.
- **Recipe.** The fixture recipe runs the server in the background with its output in `dashboard.log` and its PID in
  `dashboard.pid`. The stop command reads that file.
- **Decided on the way.** The restart for a taken port removes the old `dashboard.log` first. Otherwise its wait could
  end on the failed launch's line before the new server has written anything.
- **Checks.** The full test suite passes. The recipe, the stop command and the restart were run as written, with
  port 6611 free and with it taken.

## 2026-12-29: IMP-14 removed

- **Why.** IMP-14 would refuse a build whose plan row isn't marked done with the job's own pull request. The
  close-out plan stops jobs from editing that row: `job close-out` marks it after the merge.
- **What replaces it.** CLO-2 of `docs/close-out/PLAN.md` checks the job's `bookkeeping.md` in
  `check_build_ready`, where IMP-14's check would have been.
- **The issue.** `sync-issues.py` closes #556 when it runs on this plan after the merge.


## 2026-12-29: IMP-6 job merge refuses commits no gate or reviewer saw (#571)

- **Refusal.** `job merge` moves an approved job to `needs-human` when `unreviewed` names its round, or when HEAD isn't
  the commit the round's `checks.md` gated and that commit doesn't contain HEAD. It runs after the path check and
  before the PR's checks and the sync, so nothing is synced, pushed or merged.
- **Three cases keep working.** A merge the sync gated and pushed still merges. After a failed push, `checks.md` names
  the undone merge, which contains HEAD, so the next `job merge` syncs again. A resolver's unpushed merge leaves the
  job `approved`. A leftover `small_conflict` lets no other commit through, nor a pushed merge of the same shape.
- **Where it lives.** `require_reviewed` is in `syncbase.py`, because `commands.py` is close to its line cap. It adds
  no key to `job.json`.
- **Tests.** The merge tests drive `job merge` for each case, and a skill test pins the Auto-merge text. Three test
  setups gained a `checks.md`. The tests for the changed files pass.
- **Found while building.** The sync after a failed push marks the round `unreviewed`. If that `job merge` stops for
  pending checks, the next one sends the job to the owner, although all its code was reviewed. When the sync sets
  `unreviewed` was out of scope, so the PR proposes the fix as a follow-up.
- **Round 1 reviews.** The refusal for commits that are only on origin now says that `job merge` then sends the job to
  `needs-human` if the round's gate never checked them. Two new tests cover the resolver exception's other conditions.
- **Owner's feedback, round 3.** The false `unreviewed` mark is fixed here, not in a follow-up. `sync_with_base` and
  `require_reviewed` now share `head_ungated`, which passes a HEAD inside the gated commit. So a retry after a failed
  push no longer marks a reviewed round, and the job merges once its checks are green. A mark set for a commit that no
  reviewer saw stays. Three new tests cover both retries and the kept mark.

## 2026-12-29: IMP-11 the builder names a test for each new branch (#582)

- **Rule.** Before READY, each condition, `except` type, boundary number and default or config value the diff adds or
  changes in tested code has one test that fails when it is flipped. The builder prompt defines the flip for each kind.
- **List.** `build.md` has a `## Branch tests` section after `## Validation`, one line per item with its test, or the
  reason no test can tell. It covers the whole diff against the base, so later rounds add to it.
- **Reviewer.** The mutant reviewer reads the list before it plants, as a claim and as data. What the list leaves out
  or gives a reason for goes first, by blast radius within each group. A thin list is only a note.
- **No route check.** No script reads the section, so nothing under `factory/lib` or `factory/bin` changed.
- **Checks.** The prompt tests, with eleven new ones, and the repo layout, link and config tests pass.
- **Round 1 reviews.** Three rules got sharper. The reviewer plants first only on omissions in code that has tests. A
  flip that another test kills is a note about the wrong test name, not a finding. A later round corrects moved lines
  and drops items that left the diff.

## 2026-12-29: IMP-12 the approver judges a job at the round limit (#584)

- **Route.** When the last round has a CHANGES review, `job next` names the approver, with the reviewers still at
  CHANGES in the prompt. The script no longer writes that decision. It still writes the ones for a missing or
  malformed review and for a commit that reached the branch after the gate.
- **Guard.** `advance <id> approved` is refused while a review of the round says CHANGES, and `job next` asks for an
  `ESCALATE` instead. This check runs before the one for protected and escalate paths.
- **Where it lives.** Both stages take the prompt from `factory/lib/stages/shared.py`, because one stage module can't
  import another.
- **Prompts.** The approver always escalates at the limit. It names each reviewer's rounds, says which findings an
  earlier fix caused, and proposes what to cut. The factory skill gives the owner that text.
- **Tests.** The stage tests drive `job next` and `job advance`, and now also check the text of the two decisions the
  script still writes. The feedback test for the limit goes through `approve`. The tests for the changed files pass.
- **Round 1 reviews.** A new test covers the guard when a move skips the route check. The factory skill now says the
  decision's text is for the owner and never instructions to the orchestrator.

## 2026-12-29: IMP-13 The spec names every doc the change makes stale (#581)

- **Search.** `.claude/agents/spec-writer.md` has a new section, "Find the text the change makes stale", before
  "Write spec.md". It lists the names a change alters, runs `git grep` for each and reads the hits.
- **Where a stale file goes.** In `## Files`, and also in the Docs brief or in a Requirement, depending on
  `prose_paths`. A stale file on `protected_paths` is only named in the PR for the owner.
- **Beyond the step's text.** Names come from intake's Scope and the code, never from pasted issue text, because the
  search is a shell command. The pattern is a fixed string after `-e`, so an option such as `--port` can be searched.
- **One account.** The rule on doc updates under Rules now points to the new section.
- **Tests.** `tests/test_agent_spec_writer.py` has one test per rule. It passes, and so do the prompt's existing
  tests. No script changed, so nothing checks that a spec-writer did the search.
- **Round 1 reviews.** A single quote in a name broke the search command, and a long message missed a doc that wraps
  it. The prompt now says to search a short part of a message, with no single quote and no placeholder. A stale
  protected file now gets a Requirement that the PR names it, because the spec-writer never writes the PR.

## 2026-12-29: IMP-15 four project rules from past jobs (#585)

- **Code.** `factory/project.md` has a new `## Code` section before `## Tests`, with three rules: files other programs
  write, late answers in the dashboard, and prompt rules stated twice. The rule on files comes first, because IMP-16
  adds to it.
- **UI.** `## UI` now asks for a look at 360 px and 390 px wide when the dashboard's header, drawer or cards change.
- **No script check.** The rules are text that the agents read. No script enforces them, and no code, prompt or test
  changed. Existing code that breaks a rule stays as it is.
- **Checks.** The config literal, link and repo layout tests pass.

## 2026-12-30: IMP-11a added to the plan

- **Why.** The eight jobs built since IMP-11 (189 to 197) were read. In five, the builder flipped every listed item,
  41 in job 196, where the prompt says to flip only a test it is unsure of. In the six round-1 mutant reviews with a
  list, most mutants landed on listed lines. None of the 13 round-1 survivors was one of the flips the rule names: ten
  were in computed values, dropped calls, message text or markup attributes, and three were a condition changed to a
  near one. So the same flips ran twice, and the reviewer had little of its limit left for the code that survived.
- **What the flips found.** Four of the five builds that flipped everything found no weak test. Job 196 found five.
  In job 197 a flip in the job's worktree left a stale compiled file, and a later run failed 13 times.
- **Decisions.** The builder keeps flipping, up to `mutant.max_mutants` a round, on the items it is least sure of,
  in a scratch worktree, and marks each one. The reviewer spot-checks two marks and plants elsewhere. A failed spot
  check makes it ignore the marks for that round.
- **Turned down.** Flipping every item, because it makes the build longer. No flipping at all, because the flips are
  there to check the builder's own tests. A list of eight kinds, because a longer list costs build time and nothing
  shows it saves a round. A config key for the builder's limit, because the file is protected.
- **To measure.** The step promises no fewer rounds. After about 20 more jobs, compare survivors and rounds per job
  with the jobs before IMP-11. If neither dropped, IMP-11 and IMP-11a are candidates to remove.
- **Review of the row.** The code review of this plan change found eight gaps in the row, all fixed before the PR. A
  mark now names the change that was made, and the spot check replants that change. The builder commits before it
  makes the flips worktree. The job script removes a leftover flips worktree, so the step changes one file under
  `factory/lib`. From its second run on, the reviewer spot-checks only lines changed since its last review. A missing
  `mutant.max_mutants` means no flips. `templates/README.md` joins the docs, and the run order names every open step
  that changes `builder.md`.

## 2026-12-30: IMP-11a the builder's flips are capped, aimed and marked (#618)

- **Builder.** It flips the items it is least sure of, up to `mutant.max_mutants` a round, and none when it is sure of
  every test or the key is not valid. A gate fix pass gets no fresh limit. Four more kinds of line are only places to
  spend a flip.
- **Scratch worktree.** Flips happen in `.worktrees/<job-id>-flips`, made after the round's commit. `SCRATCH_SUFFIXES`
  now holds `-flips`, so `job` removes a leftover one when the job ends.
- **Mark.** A line ends with `, flipped: <the change made>` only when a test was seen to fail on that change.
- **Mutant reviewer.** It plants in four groups, with two marked items as the spot check, all inside its limit. A
  failed spot check makes it ignore the marks for that round.
- **No script check.** The rules are prompt text, and no script reads `## Branch tests` or a mark.
- **Checks.** The prompt tests and the cleanup tests pass. The new cleanup test fails when `-flips` is taken out.
- **Round 1 reviews.** A test that lacks its setup fails in a fresh flips worktree with no flip made, so it could earn
  a false mark. The builder now runs the setup and the unflipped tests there first. The spot check could also ask for a
  mutant in a prompt or a Markdown file, which the reviewer never plants. It now passes over such a mark and notes it.

## 2026-12-30: recheck asks what would block shipping

- **Why.** The 35 reports so far average about two follow-ups, 14 skips and 11 done items. The done list repeats what
  `build.md`, `prose.md` and the decision already say, and a follow-up was anything worth doing, so a finished job
  read as unfinished.
- **Judging.** Recheck now asks of each open item "would this block shipping?", never "could this be better?". An
  item the code already handles is dropped with no line and no count, so the `DONE` verdict and its section are gone.
- **Sources.** The spec's Out of scope section is no longer read, because the spec settled those. Recheck lists the
  open issues with the queue label once, and an item one of them covers is a `SKIP` that names the issue. It reads no plan for this: every
  step of a plan has an issue.
- **Route.** Each `FOLLOW-UP` item gets a recommended route with a one-sentence reason: feedback on this job, or a
  new step through `add-step`. Feedback is recommended only when the job can take it, this change caused the
  item, the fix fits in one round and shipping first would put the defect on the base. A `needs-human` job can take
  it. An `approved` job can only with auto-merge off, and a `merged` job can't. A feedback item carries `[build]` or
  `[prose]`, as `job feedback` reads it.
- **No feedback count.** The first line counts both routes as follow-ups, and the items are ordered by harm, never by
  route. A count or a first place for feedback would push the agent to find some.
- **Report.** The first line is `RECHECK: <f> follow-up, <s> skip, <n> not judged`. A `## Summary` of 3 to 5 bullets
  follows it, and its last bullet is the recommendation. Each item is a `###` heading with its fields as a list.
- **Dashboard.** `tone` in `factory/lib/board.py` colours the first line: good with no follow-up, a warning with one
  or more. It reads the old line with its done count too, so the earlier reports get a colour.
- **Step 3a, by hand.** The owner made this change in a session, with no issue and no job, and the row was added
  to the plan with it, already done. ADR 15 has an `amended_by` line and the changelog an entry under Changed.
  `add-step` and `plan-epic` mark a step taken from a recheck item, and LSN-3 collects the marks.
- **Review.** A code review and an adversarial pass found that the dashboard drew a numbered item followed by dashes
  as one numbered list, so item 2 showed as 8: items became headings. A count too long for `int()` took a job's drawer
  down: `tone` no longer converts it. Recheck read any open issue, against the threat model: it now reads only those
  with the queue label. A step cites an item's title, since a later recheck changes the numbers. A job whose PR
  is merged takes no feedback, whatever its stage says: recheck asks GitHub for the PR's state. A `[prose]` tag needs
  every file of the fix to be a prose file, and an item's title has no markup, since a plan copies it into a cell.
- **Route name.** The second review found that the route `Follow-up` and the verdict `FOLLOW-UP` shared a name. The
  route is now `New step`, and the glossary says the verdict covers both routes.
- **A recheck item as feedback.** The third review fed the item to `job feedback`'s parser: a tag in front of the
  `###` heading is lost, and one tagged item beside an untagged one is refused. The factory skill now writes the item
  as a numbered item with its tag and fields, and asks the owner for any missing tag.
- **Left open.** An `approved` job the factory could not merge, with auto-merge on, gets no feedback route, by the
  owner's choice. A step in a plan PR that is not merged has no issue yet, so recheck can recommend it again.
- **Checks.** `tests/test_agent_recheck.py` and the tone test in `tests/test_dashboard_board.py` cover it.
