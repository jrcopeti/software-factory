# Close-out devlog

## 2026-12-29: the grill and the plan

- **Why:** every job wrote the epic's plan row, its devlog entry and a changelog line in its own pull
  request, so jobs with no code in common conflicted. `job sync-base` resolved those conflicts by script,
  and then grew: four steps of the improvements plan are about the merge commit it leaves on a branch. The
  owner asked for a way to keep the three records without that cost.
- **What was turned down first.** One small file per job for each record, joined later, removes the
  conflicts and adds three kinds of tracked file; the owner found it neither simpler nor useful. Reading a
  step's status from its GitHub issue reverses the direction the owner wants: the plan is the source and
  the issues follow it. Git's union merge is ignored by GitHub when it merges a pull request.
- **One writer.** The builder writes `bookkeeping.md` in the job folder, an idea of the owner's, and
  `job close-out` records merged jobs in one pull request. ADR 17 records it. The owner accepted that a row
  says `todo` between a job's merge and the close-out's, since `job close-out` lists exactly those jobs.
- **The move alone was not worth it.** Checked in the code: `job feedback` and `job merge` sync whenever a
  branch is behind, conflict or not, so removing the conflicts would not remove the syncs. The gain comes
  from the second half: once a conflict is rare and always real, the base can reach a branch by a clean
  merge or in a round, and the command, the resolver and their state can go. ADR 18 records it.
- **Auto-merge on or off.** The first draft let a behind branch merge while the owner merges by hand. The
  owner refused a design that depends on a setting, so one rule holds for both: a pull request merges only
  when its branch holds the newest base and its checks are green there. Checked: the repo's CI runs on
  GitHub's trial merge, but not again when the base moves, and the ruleset's strict policy is off.
- **What started IMP-5 doesn't come back.** That was feedback about a file the base had and the job's
  worktree lacked. A feedback round now starts with a merge of the base, so the builder has the file.
- **Checked for the plan:** the gate adds two checks to the repo's CI, protected paths and the leak check,
  and both read only the branch's own changes, so a clean merge of the base made by GitHub loses neither.
  `gh` here has `pr update-branch`. `CHANGELOG.md` is named by no core rule, only by this repo's plans.
- **Changed while writing the rows.** The grill had six steps with the builder's change first. The command
  comes first now, so no merged prompt names a command that isn't there, and the conflict work is two
  steps. The close-out got a `--here` option, because the planning skills write into their own branch and
  open their own pull request. The gate's leak check reads `bookkeeping.md`, and the close-out scans what
  it writes, because that text reaches a public file without passing through a job's diff. All-prose
  feedback on a conflicting branch goes to the builder, who has to merge first.
- **IMP-14 is removed** from the improvements plan in this pull request. It would refuse a build whose plan
  row doesn't cite the job's pull request, and after CLO-2 no job edits that row. CLO-2's check of
  `bookkeeping.md` takes its place in `check_build_ready`.
- **Not verified:** that a merge `gh pr update-branch` makes starts the repo's checks. CLO-6's Done when
  asks the builder to show it on a pull request.
- **The code review of the plan found nine problems in these rows, all fixed.** A job the owner merged on
  GitHub keeps its old stage until `job queue` runs, so the close-out moves such jobs to `merged` itself.
  The close-out's branch began like this epic's own plan branches, so it is `chore/close-out-<date>`.
  `read_bookkeeping` can't raise `Refused` from `reports`, so it raises `ValueError`. A merge GitHub made
  brings the base's own commits with it, so the fast-forward test follows first parents only. `job feedback`
  tested for a conflict on a base it hadn't fetched. A job with no step could wait forever where no
  changelog can be written. A `needs-human` job that conflicts had no route, so the skill tells the owner
  that feedback starts the round. BRN-11 waited for IMP-14, which is gone. And CLO-7 left the dashboard
  page reading resolver data that the board no longer sends.

## 2026-12-30: CLO-1 The close-out command (#620)

- **Command.** `job close-out` lists what no record shows yet, `--yes` opens a pull request with it and `--here`
  writes it into the current checkout. One computation in `factory/lib/closeout.py` serves all three, so the list
  and the written text can't disagree.
- **Shared move.** `take_merged` in `factory/lib/stages/machine.py` moves a job whose pull request is merged on
  GitHub. `job queue` and `job close-out` both call it.
- **Bookkeeping file.** `read_bookkeeping` is strict where the plan left a choice open. It refuses text before the
  first heading, an empty section, a line with no indent inside a code fence, and a Changelog item that ends in a
  fence.
- **Scans first.** The checks run on the text before anything is written, so a match has nothing to undo.
- **Checks.** The new tests pass on Python 3.11 and 3.15. Changing lines by hand showed two gaps: no test covered a
  file git ignores, which `--here` refuses to write, and one condition was redundant. Both are fixed.
- **On the real jobs.** The finding was run over the 188 merged jobs, without asking GitHub. It gave no `warn` and
  no `record` line, because none has a `bookkeeping.md` yet and every row they name is done.
- **Round 1 reviews.** A model with no price, a null state from GitHub and a damaged `pr_url` now each cost one `warn`
  line. The first stopped the whole run, the second was silent and the third was a traceback. A changelog item now
  goes right after the last item of its section, above a rule or a link reference that ends it. Eight paths no test
  covered got one.
- **Round 2 reviews.** `--here` from a folder that is gone is a refusal, not a traceback. A new changelog section goes
  above a `---` that sits right under an item, whatever the item's bullet.

## 2026-12-31: two gaps in the records, added to CLO-2 and CLO-3

- **Where they come from.** The follow-up report of CLO-1's job named both, and smoke runs of the merged command in
  a scratch clone, with copies of the real jobs, showed both.
- **A link to another job's pull request (CLO-2).** The close-out takes a link that ends `/pull/<n>)` anywhere in the
  changelog as the record of pull request `<n>`. One job's item linked another's, and the other job was printed as
  recorded while its changelog lines were missing. `read_bookkeeping` will refuse such a link, so the builder
  learns of it before the job leaves `build`.
- **A linked worktree (CLO-3).** Job folders aren't tracked, so the script of a linked worktree finds none and prints
  `close-out: nothing to record`. There the planning skills will call the main checkout's script. The command in
  the row was run from a linked worktree and from a folder inside it, and recorded the waiting jobs both times.
- **Not changed:** the code of CLO-1. No job writes a `bookkeeping.md` before CLO-2, so nothing can be lost yet.
- **The code review of these rows found three problems.** A main checkout behind the base has an older script, so the
  skills stop on any non-zero exit. The parent of git's common folder isn't the main checkout in a submodule, so the
  long command is used only in a linked worktree. A link added to the changelog by hand is still taken as a record,
  which is accepted and listed under Open.

## 2026-12-31: CLO-3 says merge or close

- **Wording.** On the refusal over an open close-out pull request, the planning skills tell the owner to merge or
  close it, as the refusal itself says. The row said to merge it, and the pull request may be a stranger's.

## 2026-12-31: CLO-2 The builder writes the bookkeeping file (#623)

- **Built.** The builder writes `bookkeeping.md` as the last thing of round 1. `check_build_ready` refuses to let a job
  that builds a branch leave `build` without a valid file, with a Devlog of `None.` on an epic step, or when the
  round's commits change a plan, a devlog or the root changelog.
- **Links.** `read_bookkeeping` refuses a pull request link in a Changelog item, also in a fence. The reason says to
  write `#<n>`.
- **Gate.** The leak check reads the file when it exists. Bytes that aren't UTF-8 are replaced, so they hide nothing.
- **Shared helpers.** `epic_marker` is now in `factory/lib/issue.py` and `is_regular` in `factory/lib/paths.py`, because
  a stage module can't import `closeout`. The close-out uses both and its tests pass unchanged.
- **Prompts.** The builder, spec-writer, code reviewer and approver, the conventions, two skills and `AGENTS.md`
  changed together. A test runs `read_bookkeeping` on the example in the builder's prompt.
- **Checks.** Eight changes made by hand each failed a test. `base_refusal` already refuses a round that brings in
  a base commit, so `not_from_base` matters only when a merge brings back the version of one the branch already had.
  CLO-4 will allow more such merges.
- **Round 1 reviews.** With a `prose_paths` glob that matches a shared file, a fix pass could refuse both the edit and
  its undo, and the refusal sent the builder to `job brief-add`. The prose check now leaves the three files to the
  close-out check. A spec's `## Files` and `job brief-add` refuse them, so the prose-writer never gets one. Five tests
  missed a wrong change to the code, and each now catches it.
- **Left open.** A finding only about `bookkeeping.md` ends in `STATUS: BLOCKED`, because a round that a review started
  needs a commit to leave `build`. The pull request proposes a follow-up.
- **The old way, for the last time.** This job marked its own row and wrote this entry and its changelog lines itself.

## 2027-01-01: step 1a planned, one changelog format

- **Where it comes from.** A smoke run of `job close-out --yes` in a scratch clone, with a copy of CLO-3's job taken
  as merged, wrote a correct plan row and devlog entry. Its changelog line differed from the file in three ways: the
  link came after the final period, the last line was about 170 characters, and the item went to the end of Changed,
  below the oldest entry. CLO-1 was built as its row asked, so the row was wrong, not the code.
- **A standard for every project.** `closeout.py` is installed with the factory, so the format applies to each
  project that uses it. The owner chose to write it down in `factory/conventions.md`. A config key was turned down:
  no second project needs another order yet.
- **Position.** New items go first in Added, Changed and Fixed, as those sections mostly read today. Upgrading is
  oldest first, so new items go last there.
- **Order.** CLO-1a comes before the first close-out. Pull request #624 (CLO-3) waits for it, because after that merge
  the planning skills run a close-out themselves.

## 2027-01-01: step 2a planned, one devlog format

- **Where it comes from.** CLO-3's job was the first to write `bookkeeping.md`, and its Devlog left out what the reviews
  found. Before CLO-2 the builder's prompt asked for "what the checks and reviews found". CLO-2's row said only "what
  the checks found", and the prompt took that wording.
- **The format.** It comes from the 125 entries for a pull request in the twelve devlogs: a median of 15 lines, 88 that
  mention the reviews, and bold labels in the newest ones. The owner asked for it to be a written standard in
  `factory/conventions.md`, as the changelog format is.
- **Who checks it.** A script refuses an item with no label and a Devlog with no Checks item. The code reviewer judges
  whether a fixed finding is missing. The close-out's reader stays as it is, or files already written would be refused.
- **A round with no commit.** A missing line is now a finding, and `bookkeeping.md` isn't in the branch, so its fix makes
  no commit and the round would stop for the owner. Such a round goes on when nothing else is open. Job 200's recheck
  proposed this.
- **Turned down:** the missing line as a Note only, which would let the gap through.
- **The code review of the row found these problems, all fixed.** A round with a `bookkeeping.md` finding and equivalent
  mutant claims had no way out. The reviewer lacked the builder's exceptions. A fix to `bookkeeping.md` would itself
  have needed an item, and so a new round each time. The code reviewer read only its own earlier review, so it
  couldn't see what the others found. A fix by the prose-writer needs no item, because the builder may not run then.

## 2027-01-01: CLO-1a The close-out writes one changelog format (#627)

- **One item format.** `write_record` puts the pull request link before the item's final period. When the
  last line would pass 120 characters with them, the link and the period go on a new line, indented two
  spaces. The item's own text is never rewrapped.
- **Newest merge on top.** `add_to_changelog` puts a job's items above the first item of Added, Changed
  and Fixed, and after the last item of Upgrading. The order in which jobs are processed stays oldest
  merge first, and that is what puts the newest on top.
- **HTML comments are text.** Review found that a commented-out example item above the first real one took
  the new item into the comment, where no reader sees it. Items and headings inside an HTML comment in the
  changelog no longer count.
  A `---` right under a comment counts as a rule, so a new section or item stays above it.
- **Title.** The commit and the pull request say `1 job` or `<n> jobs`.
- **The standard.** `factory/conventions.md` has a Changelog section that covers only what the close-out
  writes.
- The tests that exercise the end of a section's items now use Upgrading, the one section that still adds
  there.

## 2027-01-01: CLO-2a The devlog entry has one format and records the reviews (#630)

- **The standard.** `factory/conventions.md` has a `## Devlog` section with the heading and the labelled items of a
  step's entry, in order. Planning entries and old entries stay as they are.
- **The builder's prompt.** Its `bookkeeping.md` example shows that format. From round 2 on it adds a reviews item for
  each earlier round with a fixed finding, with three exceptions, and a feedback item for a round the owner started. A
  round that only corrects `bookkeeping.md` ends READY and no longer BLOCKED.
- **The code reviewer's prompt.** From round 2 on it reads every review of the earlier rounds, as claims to check. A
  Devlog that leaves out a fixed finding is a finding, with the builder's three exceptions.
- **The label check.** `check_records` refuses an epic step's Devlog when an item has no bold label ending in a period,
  or when no item is labelled `**Checks.**`. The refusal gives the item's position and not its text.
- **The round with no commit.** `builder_ran` accepts one when each review at CHANGES is the code review, with every
  finding naming a `bookkeeping.md` rewritten this round, or the mutant review, answered by equivalent claims.
- **Decisions.** A label may hold any character but a second `**`, so `**Built** it. **Checks.** ran` isn't read as
  one long label. The reviewer's prompt says to keep a code problem in its own finding, because the route only looks
  for the file's name in a finding.
- **Checks.** The tests of the build stage and of the two prompts pass. They drive both new routes through `job next`
  and `job advance`, up to the reviewers the next round names. Nine conditions were flipped by hand, and the tests caught
  eight. The ninth, a mutant review with no finding and no claim, got a test that catches it.
- **Round 1 reviews.** The code, spec and adversarial reviews passed. The mutant review found five changes to the code
  that no test caught: a claim answering the adversarial review, a claim covering a finding that asks for a test, a label
  in a nested item, a code finding that says "bookkeeping" without the file's name, and one claim more than the findings.
  Each got a test that fails on its change. The code stayed as it was.

## 2027-01-01: CLO-3 The skills run and announce the close-out (#624)

- **Factory skill.** One section, The close-out reminder, holds the rule, and both run forms name it at
  their start and end. It lists the waiting jobs and never writes. A failed reminder doesn't stop the run.
- **Planning skills.** `plan-epic`, for a new plan and for changed steps, and `add-step` run
  `job close-out --here` right after making their branch. In a linked worktree they call the main
  checkout's script. What it wrote is staged, committed and announced with the plan.
- **Diff rules.** The checks that allowed only the plan and devlog in the diff now also allow the files
  the close-out wrote. The skills' own edits stay limited as before.
- **Checks.** A test takes the linked worktree command from both skill files and runs it in a linked
  worktree. The job is recorded there, and the main checkout stays unchanged. With the command removed
  from `add-step`, or changed to the worktree's own script in `plan-epic`, the tests fail.
- **Round 1 reviews.** No test showed that `--here` checks for uncommitted changes in the checkout it writes to, and
  not in the main one. Two tests now cover it, and both fail on the reviewer's change to the code.

## 2027-01-01: CLO-4 to CLO-6 changed, `job` makes the conflict merge

- **What happened.** Job 204 built CLO-4 as planned, with a builder that merges a base that conflicts.
  Its security review showed two cases where such a merge drops the base's code and the reviewer pick
  doesn't see it: a conflicted code file kept as the branch had it, and a code change of the base put
  back in a merge where only a prose file conflicted. The builder stopped, because the fix changes
  the reviewer pick and the row said no rule changes.
- **The owner's rule.** Only `job` brings the base into a branch. An agent may start the command and
  never runs the merge.
- **Options.** Four were put to the owner: `job` commits the conflict and the builder edits; keep the
  resolver for every conflict; no agent resolves a conflict; rebuild the branch on the newest base.
  The owner took the first.
- **The grill.** `job` commits the merge with git's markers, the conflict merge, and keeps it in the
  worktree until the builder pushes the resolved round. `job advance` refuses to leave `build` while
  a marker is left. The round gets every routed reviewer by the rule that already exists, so the
  pick doesn't change. A conflicted prose file takes the base's version with a `job brief-add` note,
  as job 204 built it. A conflict git can't mark starts no round and goes to the owner, and an
  approved job with one moves to `needs-human`.
- **Records.** ADR 18 is amended, and `GLOSSARY.md` has a Conflict merge entry.
- **The steps.** No number changed. CLO-4 and CLO-5 are rewritten where they named the builder's
  merge, CLO-6 names the new outcome of CLO-5's move, and CLO-7 is as it was. `unresolved` goes in
  `factory/lib/paths.py`, because CLO-7 deletes the two files that read markers today.
- **Job 204** keeps its pull request, #632, and gets the changed row as feedback after this plan is
  merged. The review of this plan found that feedback never rewrites a job's `spec.md`, and that the
  spec reviewer judges the branch against it, so the builder and that reviewer would have pulled
  opposite ways. The owner chose to have the spec rewritten by hand and to read the diff, over
  closing the pull request and building the step again.
- **Review.** Six more findings changed the rows: marker lines with git's `:<path>` ending or CRLF, a
  second try of CLO-5's move after a kept conflict merge, the merged base commit as the version a
  prose file is compared with, a conflict in a file the close-out writes, a file both sides added,
  and CLO-6's sentence that it makes no merge.

## 2027-01-02: CLO-4 A feedback round starts on the newest base (#632)

- **Round start.** `job feedback` brings the branch to the newest base before its round starts. `take_base` in
  `factory/lib/stages/shared.py` takes in clean base merges that only origin has, merges the base, and pushes when
  origin has the branch. It runs no gate and saves nothing in `job.json`. A failed push, uncommitted changes or an
  untracked file in the way refuses, and no round starts.
- **Conflict merge.** When the base conflicts, `commit_conflict` commits the merge with git's markers left in and doesn't
  push it. The round starts on that commit, and the builder's prompt names the files to resolve by editing.
  All-`[prose]` feedback goes to the builder in that case. A conflict git can't mark, in a binary file, a file one side
  deleted or a file the two sides renamed differently, starts no round, and the refusal prints the commands for the owner.
- **Unresolved files.** Once the branch holds a merge of the base that conflicted, `unresolved` in `factory/lib/paths.py`
  looks for git's markers in every file the branch changed, under the name the file has now. It works from the commits
  alone. The builder's prompt, the stage pick, the push of a later clean merge and the move out of `build` all read it, and
  the round can't leave `build` while it names a file.
- **Prose and close-out files.** The builder settles such a conflict with the merged base's version, which the checks on
  those files accept only for a file that held markers when the round began. The prompt names the merged base commit. When
  the branch renamed the file, the base's text goes under the new name, unless the base has that name too.
- **Prompts.** The builder's prompt says that only `job` merges the base. The factory skill and its conflicts reference no
  longer sync before feedback.
- **Decisions.** When a conflict is left over two merges of the base, the version the checks accept is the newest merged
  base's, so an older one can't drop a newer change. A clean merge made on top of unresolved markers isn't pushed either,
  because the push would carry the markers to origin. The owner chose to check every file the branch changed for markers,
  not only the ones that conflicted, so a rename can't hide them. The accepted cost is that a file the branch changed that
  holds such a line on purpose also keeps the round in `build`.
- **Checks.** The tests of `job feedback`, of the build and review stages and of the prompts pass. Hand-made changes to the
  new code each made a test fail.
- **Round 1 reviews.** Feedback on a job with an unsettled small conflict started a round that could not leave its gate:
  the move now drops the record, and the skill holds feedback while a resolver runs. A test now shows that feedback pushes
  nothing when the branch already has the newest base. The changelog gained the git version and two refusals. The security
  review found that a builder's merge could drop base code without widening the reviewer pick. Round 3 closes that.
- **Round 3 feedback.** The owner changed the plan: only `job` merges the base. The builder's merge of a conflicting base,
  built in round 1, is gone, and every base commit a builder brings in is refused again. `job` commits the conflict merge
  instead. A round on it doesn't start at the commit the last gate passed, so every routed reviewer runs with no change to
  the pick's rules.
- **Round 3 reviews.** A conflict in a prose file the branch renamed could not be settled, and deleting the file was
  accepted: the checks now find the base's text under its old name. The command in the builder's prompt could read the
  wrong merge, so the prompt now names the commit the checks use. Three new tests cover a fix pass that puts old prose
  back, a conflict settled in the base's own history, and a conflict that only `git merge` sees.
- **Round 4 reviews.** A file the branch renamed, with markers from two merges, could not be settled once the base took the
  same new name: the checks now look for the file's own name first. A merge of the base no longer replays resolutions git
  recorded earlier, which left no markers and refused the feedback for a false reason. Three more tests cover which base
  commit the prompt, the refusal and the prose check use.
- **Round 5 reviews.** Markers in a file that the base or the builder renamed after the conflict merge were no longer found,
  so they could reach origin and the gate: the check now covers every file the branch changed. Two more tests cover a prose
  file the base emptied, and a file whose own text names a path the base doesn't have.
- **Round 6 reviews.** One more test covers a conflict that first comes in during a round: it doesn't make a prose edit count
  as a settled conflict. The code was already right.
- **Left open.** The Decisions bullet of `docs/improvements/PLAN.md` that says only `job sync-base` brings the base in is
  stale. The pull request names it for the owner.

## 2027-01-02: CLO-5 An approved job that conflicts gets a round (#634)

- **The conflict round.** `job advance <job> build` on an approved job needs no feedback when the branch conflicts
  with the base or still holds conflict markers. It uses the same code as the feedback round: the conflict merge,
  a fresh round limit and the approved label off. Its last side effect is one PR comment headed
  `### Factory: conflict round`.
- **The handover.** A conflict git can't mark is now the refusal type `Unmarkable`, which carries a second text
  for a public comment. `cmd_advance` catches it and hands the approved job to the owner with one comment headed
  `### Factory: conflict for the owner`. `job feedback` still only refuses.
- **The factory skill.** `SKILL.md` and `references/conflicts.md` send a conflicting approved job to this move, and
  a `needs-human` one to the owner's feedback. Neither names `sync-base` any more.
- **Decisions.** The commands in the comment name the worktree as `.worktrees/<job-id>`, because the absolute path
  holds the owner's home folder. An approved job with newer feedback keeps the feedback path, so a conflict git
  can't mark is then only refused.
- **Checks.** The tests run `job advance` against a local origin and a fake `gh`. They cover the round, the handover,
  the refusals, a retry after a failed `gh` call, and the commands of the comment run as written. Fifteen
  changes made by hand to the code each failed a test. Later rounds made four more, with the same result.
- **Round 1 reviews.** A handover after a failed try told the owner to push without naming the files that still held
  conflict markers, and now it names them. A merge made on GitHub that had already settled the conflict still started
  a round with no work, and now the move tests the branch on origin when the worktree is only behind it. Two gaps in
  the tests, on feedback as old as the decision and on a prose move, each got a test.
- **Round 2 reviews.** After a failed try, the command printed for a branch with new commits on origin merged and
  pushed in one line, which put conflict markers on the PR. While markers are left it no longer pushes with the
  merge, also for `job feedback`. Two gaps in the tests of a kept conflict merge each got a test.
- **Round 3 reviews.** The text from the round before told the owner not to push at all. An owner who resolved every
  marker was then told that the branch doesn't conflict, while the PR still did. No test had markers in two files.
  Both were fixed in the next round.
- **Round 4 feedback.** The owner asked for those fixes in text, docs and tests only. The refusal and
  `references/conflicts.md` now say not to push while a file still holds markers, and to push once all are resolved.
  The refusal prints the push as its own command. A test runs the printed steps and ends with a PR that no longer
  conflicts, and another checks that every file with markers is named.
- **Round 4 reviews.** No test checked that the printed merge commits without opening an editor, as it must in a
  terminal. A test now runs it with an editor that fails.
- **Left open.** `job merge` still makes its own sync, and `job sync-base` still exists. They are later steps of this plan.

## 2027-01-02: CLO-6 job merge updates through GitHub and reads the commits (#635)

- **Merge.** `cmd_merge` no longer calls `sync_with_base`. It takes in the clean base merges only origin has, through
  `take_origins_merges`, which `take_base` now uses too. A branch that conflicts with the base gets the same move as
  `job advance <id> build` (`advance_and_save`, shared by both commands). A branch that is only behind is updated with
  `gh pr update-branch`. Both refuse with exit 1, and the merge happens on a later call once the checks are green.
- **Reviewed commits.** `reviewed_head` in `factory/lib/reviews.py` replaces `require_reviewed` and `head_ungated`: the
  commit the round's gate passed must be HEAD, or have only clean base merges on top. The `unreviewed` key is no
  longer written or read.
- **Skill.** The factory skill retries after an update inside the same limit of calls, and follows the job's stage
  after a conflict. The small-conflict steps for `job merge` are gone. What a recorded small conflict still needs moved
  to "Resuming a small conflict" in `references/conflicts.md`.
- **Decisions.** The conflict test is `branch_conflicts`, the one the conflict round makes, so the two can't disagree.
  An unpushed HEAD is refused before an update and before the merge. A resolver's unpushed merge now goes to the owner.
- **Checks.** The tests of `job merge`, `job feedback`, the waiting stages, `job sync-base`, `job resolve-check`, the
  skill and the reference pass. Thirteen items were flipped by hand over three rounds, and a
  test failed on each.
- **Round 1 reviews.** A base that renames a file could move the branch's change of it onto a protected or escalated
  path after the path check, so `job merge` checks the paths again once it has taken in GitHub's update. Green checks
  of the commit before the update could count for the updated one, so only the checks GitHub reports for the branch's
  commit on origin count. A conflict round that failed partway and is retried by `job merge` has a test now.
- **Round 2 reviews.** Two gaps in the tests of `job merge`: nothing noticed when it stopped asking GitHub for the
  pull request's head commit, and a `null` list of checks was never tried. The fake `gh pr view` now prints only the
  fields asked for, and both cases have a test. No code changed.
- **Left open.** No pull request shows yet that `gh pr update-branch` starts the repo's checks, so the owner checks it
  on the first one that `job merge` updates. Until CLO-7, `job sync-base` run by hand on a branch with unreviewed
  commits records a gate pass for them, which `job merge` then accepts.

## 2027-01-02: CLO-7 Remove sync-base and the resolver (#636)

- **Commands and modules.** `job sync-base`, `job resolve-check` and exit code 3 are gone, with
  `factory/lib/syncbase.py` and `factory/lib/conflicts.py`. Either command now gets the usage text.
- **State.** Nothing reads `small_conflict`, `resolver_bases`, `unreviewed` or a resolver's report any more. An
  old `job.json` that has them keeps working, and an approved job can no longer move to `gate`.
- **Config.** The `conflicts` block left the template, `preflight` and `job`. This repo's protected
  `factory/config.json` still has it, and the two tests that compare the files pass with and without it.
- **Agents and skill.** The conflict-resolver and the skill's reference file are deleted. **Conflicts with the base**
  in the factory skill is one section, the prose-writer has two modes, and the small-conflict rule left the conventions.
- **Dashboard.** The card has no Res row and the drawer no special banner for a resolver's report. An old
  report is still listed as an ordinary file.
- **Diagram.** The sync-base box is gone, and the arrow back to build says a base conflict starts a new round too.
- **Tests.** Cases about behaviour that stays now run `job feedback`, `job merge` or plain git. The pull request lists
  each case that moved and each that went.
- **Decisions.** No migration and no warning for the old keys, since ignoring them is enough. The case of an old
  report in the drawer sits with the old-key tests, so only one test file names the removed parts.
- **Checks.** Every changed test module passes. The first gate found one stale assertion on the mutant reviewer's
  prompt, which was dropped. The fixture board was looked at in a browser at 1440, 390 and 360 px wide.
- **Round 1 reviews.** The dashboard design doc still described the resolver's rows and chip, and the factory skill
  still named a worktree to clean. Both are corrected. No test noticed when the drawer's banner stopped escaping a
  file's first line, so one now rewrites the line to markup between the drawer's two reads.
- **Left open.** The owner deletes the `conflicts` block from `factory/config.json` after the merge.

## 2027-01-02: step 2b planned, the no-commit round with prose findings

- **Where it comes from.** Job 200's recheck proposed three follow-ups. CLO-2a built the first, a round that only
  corrects `bookkeeping.md`. The two doc fixes stayed open, and a check of CLO-2a's rule found three cases it leaves out.
- **The cases.** Each was run on `main` after CLO-7. An answered `bookkeeping.md` finding or equivalent claim beside a
  `[prose]` finding names the builder again with nothing to commit. So does a `bookkeeping.md` finding from the spec
  review. A leak in `bookkeeping.md` goes to the prose-writer, who can't edit it, when only prose files changed.
- **Decisions.** `[prose]` findings are left out of the rule, because the prose-writer answers them in the same round.
  The spec review counts, because the spec turns a plan's `CHANGELOG.md` rows into requirements on `bookkeeping.md`.
- **Turned down:** a `[BOOKKEEPING]` marker in place of the file's name. CLO-2a chose the name, and the reviewer that
  asked runs again in that round, so a code problem in such a finding can still fail it.
- **CLO-4 to CLO-7 change little here.** The rule and the choice of who fixes a failed gate are as they were. Conflict
  rounds are new and also start in `build`, so a test will show that they still need a commit.
- **The code review of the row found two problems, both fixed.** A spec review finding quotes the spec line it rests on,
  and that line can name `bookkeeping.md`, so the row now reads the finding's path there and not its text. The builder's
  prompt states the rule in three places, not two.
