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
