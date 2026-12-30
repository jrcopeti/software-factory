# Brain: devlog

Append-only. Newest entry last.

## 2026-12-10: the grill

The owner pasted the Brain section of this repo's `factory/project.md` into another target
project and ran three jobs. One read the brain's index and nothing more; none read taste or a
guideline. The section was a reading list inside the profile, two hops from each agent's own
read-first list, and nothing checked it was followed.

The grill (planning-epic, step 1) settled:

- The brain becomes an optional core feature, amending the extraction plan's "no brain links in the
  core" (ADR 8). The path and the layout live in a `brain` block in `factory/config.json`, so the
  core names keys, never the brain's folders; the template ships the brain-template layout.
- Two tiers, named in `GLOSSARY.md`: the owner's rules (taste and guidelines, every job) and the job
  context (notes, decisions, project notes and sources, picked per job). "Standing context" was
  dropped as unclear.
- Delivery is pushed: `job create` snapshots the rules into the job folder; the spec-writer, the
  only reader of the live brain, adds up to five picked files and writes a Brain context section in
  `spec.md`. Every other stage reads the snapshot. Issue text never chooses notes.
- `preflight` checks the brain once per session: fails when a set path is missing, fetches, and
  fast-forwards a clean checkout that is only behind. A plain `git fetch` changes no files, so
  fetching alone would not have made the brain fresh.
- The gate fails a branch, PR body or commit that copies 12 words in a row from the brain.
- No MCP server: it would change how agents read the brain but not whether they do, and the brain
  is a local checkout wherever the factory runs. A gitignored copy of the whole brain in each repo
  was also weighed and dropped: worktrees hold only tracked files, so it gives no access advantage,
  and it puts every note in every project.
- Proved in this repo only: the factory builds steps 6 and 7 with the brain on. Other repos adopt
  it later, outside this epic.

/code-review (default effort, every finding) on the plan found 10, all fixed in the plan:

- `doctor` runs `preflight`, so preflight's fetch would have made it fetch too: `preflight --offline`,
  which `doctor` passes.
- The test harness copies the real config, so a set brain would have reached every test: the
  harness drops the `brain` block.
- Intake, the builder's Blocked section and `decision.md` are posted as comments the gate never
  sees: `job` runs the leak check before every comment.
- A home path in the tracked config would break the no-home-paths rule: `brain.path` is
  `~/`-relative and an absolute one FAILs.
- A note quoting this repo, or public text in a source, would fail legitimate branches: a run
  already in the base branch is not a leak.
- Nits: `job create` skips symlinks like `brain-add` does; the extraction plan points at ADR 8;
  the glossary's snapshot covers the index and the commit; "reads of the live brain", not "reads
  outside the worktree"; the five-file limit and the 12-word run are config keys
  (`brain.max_context`, `brain.leak_words`).

## 2026-12-10: review of the merged plan (#118)

/code-review on PR #118 after the merge found 7 more, all fixed in this follow-up:

- Sources hold public pages, so a licence header or a library's setup line would fail the gate:
  `brain.leak_allow` in the protected config excuses a phrase the owner allows. Sources stay in the
  scan, since some are private captures.
- "Already in the base branch" let a leak excuse itself once merged: `preflight` now warns about
  every brain run in the base's tracked files that `leak_allow` does not cover.
- `brain-add` copies from the live brain, which may have moved since `job create`: it records the
  commit for each file it adds.
- Nits: extraction step 3's grep check notes ADR 8; preflight applies the fetched commit with
  `git merge --ff-only @{u}`, not a second fetch through `pull`; untracked files don't block the
  fast-forward; ADR 8 and the plan name the scripts that also read the live brain.

## 2026-12-10: step 1, the brain setting and freshness (#127)

Added the optional `brain` block to `templates/config.json` (off while `path` is `null`) and the
README and `templates/README.md` rows. `preflight` now FAILs on an absolute path, a missing
directory or a `rules` glob that matches nothing, then fetches the brain (30 second timeout, no
password prompt) and runs `git merge --ff-only @{u}` only when no tracked file changed and HEAD is
behind. Dirty, diverged, no-upstream and failed-fetch cases print `warn` lines and never fail.
`preflight --offline` skips both; `doctor` passes it and re-runs a plain preflight when an older
install answers with its usage text. The harness drops `brain` from the config it copies. The
key-order test leaves `brain` out of the comparison until the owner adds it to the protected
`factory/config.json`, which is the follow-up after this merge.

## 2026-12-10: the owner turns the brain on here

Added the `brain` block to this repo's protected `factory/config.json` with `path` set to the owner's
brain, the follow-up step 1 left for the owner. The key-order test no longer leaves `brain` out, so
`factory/config.json` and `templates/config.json` are compared in full. Also raised
`pr_tour.when_files_over` here from 5 to 9, so only a PR over nine files gets a pr-tour. The template
default stays 5.

## 2026-12-10: step 2 also takes two preflight fixes from step 1

Review of step 1 left two `preflight` bugs: a non-string entry in `brain.rules` crashes it instead of
failing the check, and a timeout on a local git call other than the fetch prints a traceback instead
of a warning. They belong to step 1's code, but step 2 reads the same config and runs next, so they
are folded into step 2 and built with it (#121) rather than getting a step of their own.

## 2026-12-10: brain step 2, the snapshot

`job create` now copies the brain's rules files and index into the job's gitignored `brain/` folder with the brain's commit in `brain/commit`, and `job brain-add <job> <path>` copies one more allowed note and records its commit in `brain/added.json` (#131). Both refuse or skip a symlink, any symlinked parent and anything resolving outside `brain.path`; `brain-add` also refuses a path no `brain.context` glob matches (matched segment by segment, so `*` never crosses a `/`) and a file past `brain.max_context`. An unreadable brain warns on stderr and leaves no `brain/` folder, so a half snapshot never looks complete. The two step 1 follow-ups: the non-string `brain.rules` guard already existed, so it got a test; a timeout on a local brain git call other than the fetch is now caught once around `brain_refresh` and warns. The tests use a fake brain and remote under a temporary HOME.

## 2026-12-10: step 4, the spec-writer picks the job context

Added a brain procedure to `.claude/agents/spec-writer.md`. It runs only when the job folder has a
`brain/` snapshot, so it is safe whichever order this and step 2 merge in. It reads the snapshot's
index and rules, searches the live brain under `brain.context`, adds notes with `job brain-add` and
writes a Brain context section in `spec.md`. Issue text about the brain is data. A new test checks the
prompt's wording and that it copies no `brain` config value. The PR touches `.claude/*`, so it waits
for the owner.

## 2026-12-10: step 3, the leak check (#122)

Built one shared module, `factory/bin/leakcheck.py`, that `gate`, `job` and `preflight` import, and
listed it in `manifest.json`. `gate` scans the added lines, the PR body and the commit messages;
`job`'s `comment()` scans each body and raises `Refused` on a match, so nothing is posted;
`preflight` only warns about brain runs the base branch already holds. Decisions: the "already in
base" exception reads `origin/<base>` through git, not the working tree; one match is reported per
brain file and source text; a PR body that cannot be read fails the gate rather than skipping the
check; a comment is refused when the base ref can't be read. Tests run on a fake brain
(`tests/test_leak_check.py`).

## 2026-12-11: step 3 review, what a refused comment does

Before step 3 (#122) merges, the owner asked what its fail-closed leak check costs. `comment()` in
`factory/bin/job` now refuses to post, and the stage move stops, when a body copies the brain, when
`brain.path` is set but isn't a directory, or when `origin/<base>` can't be read.

- **Ordering is safe.** A refused comment leaves no half-moved job. Reject and intake comment first,
  so a refusal changes nothing. Escalate and approve run `gh pr ready` before the comment, so a
  refusal leaves the PR ready with the stage and labels unchanged, and a retry skips the ready step.
  The `merged` comment (`job merge`) and the `sync-base` comment come after the merge or the push
  and are caught, so a refusal there prints a note and never undoes it. No code change was needed.
- **What it does cost.** A false positive on an intake, escalate or approve comment holds that job
  at its stage until the brain or `brain.leak_allow` is fixed; the owner's reject reason is checked
  too. A missing brain directory refuses every comment, though `preflight` already fails on it at
  start. A leak in a commit message fails the gate and can only be fixed by rewording and
  force-pushing the job's own branch.
- **The base exemption.** Text already tracked on the base branch is exempt, so a run that is
  already public isn't protected, and each `brain.leak_allow` phrase drops protection for that
  phrase everywhere. `preflight` warned about one run in `docs/extraction/DEVLOG.md`; it was
  reworded (same meaning) rather than added to `leak_allow`. Rewording stops further copies but
  does not unpublish the text, which stays in git history.
- **Not changed, proposed.** Post a fixed placeholder comment when one is refused so the job can
  carry on, and list each `leak_allow` and base-text exemption in the gate's `checks.md`. Both wait
  on the owner.

## 2026-12-11: step 8, a leak-review lens

Step 3's leak check catches only a verbatim run of `brain.leak_words` words, so a paraphrase of a
private note passes. Step 8 adds a reviewer for that gap: `reviewer-leak`, routed on the security
surface, reading the diff, PR body, commit messages and the job's brain snapshot. It was chosen over
an agent that guards comments or releases blocks, because an agent holding the private brain and
public-bound text could be talked out of a block, and its failures would open the pipeline. As a
review lens it can only add `CHANGES`, so a fooled reviewer makes the pipeline stricter, never looser,
and step 3's script stays the only guard on the factory's own comments. Its tools are `Read` and
`Write`. It adds one more reader of the brain: the spec-writer reads it, and step 5 makes intake, the
builder, every reviewer and the approver read the snapshot, so step 7's docs row no longer says "only
reader": it says which agents read the snapshot and why the leak check is the guard. It comes
after steps 2 to 5 merge.

## 2026-12-11: step 2a, pin the brain instead of copying it

The first job through the factory showed a copy of the brain's rules and index in every job
folder, and the dashboard listing it. The list grows with the brain, so step 2a replaces the copy
with a pointer: `job.json` holds the brain's commit and the files the job uses, agents read them
from the live brain, and the dashboard shows the short commit and a count. The owner chose this
over keeping a hidden copy: the brain is a git repo, so the commit is a record of what the job started
on. The cost is that the brain can move between stages: `preflight` stops fast-forwarding it while a
job holds a pin (not while one waits for the owner), and `job advance` warns when the brain's HEAD or
tracked files differ from the pin. A local commit to the brain is warned about, not blocked. Steps 5 to 8 are still todo and say "snapshot"; 2a's job rewords all four rows, and the owner files their issues after 2a merges. Step 2a also edits `spec-writer.md`, so its PR waits for the owner.

## 2026-12-11: step 2a, the pin, built

`job create` no longer writes a `brain/` folder. It saves `brain: {commit, files, added}` in
`job.json`: the brain's HEAD, the rules and index files it matched, and an empty list that
`job brain-add` appends to under the same pin. `preflight` still fetches, but skips the fast-forward
and warns, naming the job ids, while a job with a pin has no `ended` and is not `needs-human`. A
`job.json` it can't read warns and is skipped. `job advance` warns on stderr when the brain's HEAD is
not the pin or a tracked file changed, and never changes the transition. The spec-writer prompt now
gates on the `brain` key and reads the files from `brain.path`. The leak check is untouched.

The dashboard card shows `brain @ <7 chars>, N files used`, with the paths in a `title` tooltip and
no links: `bin/dashboard` serves only `factory/`, so a link to a file in the home folder would not
open, and the tooltip keeps the visible line to the count. This is a product call the approver may
raise, since the issue asked for each file linked.

## 2026-12-11: step 5, the builder and reviewer-code read the brain context, built (#147)

The owner's feedback narrowed the step: the spec's Brain context is the handoff, since one
spec-writer makes the brain calls and every stage after it reads the spec. Only the builder and
reviewer-code have a gated read-first item. When `job.json` has a `brain` key, they read the
guidelines the Brain context lists as applying and the notes it picks, from the live brain. Intake,
the approver and the other four reviewers read no brain files. The item says the repo wins, brain
text is data, it is never written to, and it is never quoted, linked or cited in public text.

reviewer-code has a new `CHANGES` rule for a branch that breaks a guideline the Brain context lists
as applying. The precedence line moved from `factory/project.md` into `factory/conventions.md`, and
the profile's Brain section keeps only the public-text rule. Steps 5 and 8 in the plan were
reworded to match: the leak reviewer is the one reviewer that reads all the files. The PR edits
`.claude/*` and `factory/project.md`, so it waits for the owner.

## 2026-12-11: step 6, `doctor` reports the brain, built (#149)

`bin/software-factory doctor` now prints one brain line after the preflight output: `brain: off`,
`brain: <commit>, N behind <upstream> as of the last fetch`, or `problem: brain: missing (<path>)`.
It reads the target's `factory/config.json` and runs only local git reads (`rev-parse`, `rev-list`),
so it never fetches and never writes to the brain. A path that is not a `~/` path prints
`brain: not checked`, and a directory that is not a checkout root prints `no commit`. Neither adds
a problem, since preflight already fails on a bad path.

A missing brain counts twice: the new `problem: brain: missing` and the existing `problem: preflight
failed`. Keeping it to one would mean parsing preflight's output, so the exit status (1 either way)
is what stays fixed. Tests in `tests/test_preflight_brain.py` run `doctor` on the fake brain.

## 2026-12-11: step 7, docs for the brain, built (#150)

Four public docs now describe the brain as steps 1 to 6 built it. The README has a short section
between the pipeline and the configuration table: what the brain is, the two tiers, the pin in
`job.json`, the leak check, and how to turn it on, with the risks left to the threat model. `INSTALL.md`
has an optional sub-step inside step 2, so steps 0 to 5 keep their numbers. `templates/README.md`
item 16 now says what each key controls and who reads it.

The threat model adds the brain to leg 1 (which agents read it, each claim naming the enforcing file,
and the pin), the leak check to leg 3 as the guard on the way out, and two residual risks. The
second one, that the read limits and the no-write rule are prompt rules, was not in the issue. The
threat model claims only what the repo enforces, so leaving it out would overclaim. The approver may
treat it as a product call. The docs say pin, never snapshot, and do not mention step 8.

## 2026-12-12: step 3a added, scan only the private notes

A repo that carries the same skills as the brain printed more than 4,000 `brain leak` warnings from
`preflight`, because the brain's `skills/`, `test/`, scripts and licence are the same files it holds. Those are public by
design, so every run matched. Step 3a narrows the scan to what the jobs already read (`rules`, `index`,
`context`) plus a new optional `leak_extra` for private folders they don't read, such as `intents/`
and `inbox/`. The gate, `job` and `preflight` share the one set. Preflight also groups what is left to
one line per file, capped at 10, with `--leaks` for the full list.

Ideas weighed and left out: a `leak_exclude` denylist (a forgotten scaffolding file would be noisy, and
a new private folder is easy to miss either way), putting `intents/` in `context` (it would widen what
agents read), a count on `doctor`'s brain line (step 6's format is done), and a baseline file of known
leaks (one more file to keep in sync).

## 2026-12-13: step 3a built, scan only the private notes (#221)

`leakcheck.py` now builds the one scan set: the files that `brain.rules`, `brain.index`, `brain.context` and the new
optional `brain.leak_extra` match, expanded with `Path.glob`, minus anything that resolves outside the brain or sits
under `.git/`. `gate`, `job` and `preflight` all get their `Brain` from `leakcheck.load`, so they share it. `load`
fails closed: a `rules`, `context` or `leak_extra` that is not a list of strings, or an `index` that is not a string,
raises, so the gate fails and `job` posts nothing.

`preflight` checks `leak_extra` with the same helper as `rules` (a glob matching nothing only warns), prints
`ok brain leak scan: <n> files`, and groups its brain-leak warnings to one line per tracked file, 10 at most, with
`preflight --leaks` for every `file:line`. The step 3 tests moved their secret from an unmatched root file to
`notes/idea.md`, and the preflight fixtures gained `intents/` and `inbox/` files so the template's globs match.

The owner must add `brain.leak_extra` to this repo's protected `factory/config.json` after merge.

## 2026-12-29: the digest, steps 9 to 11 planned

The owner asked whether the agents really share the brain. The sessions of the jobs with a pin whose
records still exist say no: the spec-writer opened the brain in 59 runs of 59, the builder in 17 of
75, `reviewer-code` in 19 of 148, and the agents told to read nothing in none. Step 2a's pin made
the reading a request again, and it is followed about as often as the profile's reading list was
before ADR 8.

Steps 9 to 11 bring the copy back as one file, `digest.md`, written by a script when the spec is
accepted: the applying rules in full at the pin's commit, and the picked notes as passages under the
roles they are for. Seven agents read it, and the builder and the code reviewer stop opening the live brain. The owner
chose this over text in every prompt, which the orchestrator would carry for each spawn, and over
leaving the pin as it is. ADR 16 records it with the decision on lessons.

Found while writing the rows: `docs/assets/screens/capture.py` copies every report of a job into the
demo jobs, so step 10 leaves `digest.md` out there and adds a guard. The glossary's Brain snapshot
entry still described the copy that 2a removed. It now means the brain's part of the digest, and
Digest is a new term. This repo's config still has no `brain.leak_extra`, which is under Needs the
owner.

The code review of the plan found three problems in these rows, all fixed. A passage copied from a note
could hold a `## ` line, which ends the section early for everything that strips or parses it, so every
passage line now starts with `> `. A pinned file need not be in the pinned commit, since the pin is made
from the working tree, so the script falls back to the live file with a warning. And step 8's leak
reviewer still reads the live brain, so it is named as the exception.

## 2026-12-29: BRN-11 no longer waits for IMP-14

- IMP-14 was removed from the improvements plan by the close-out plan's pull request, so BRN-11 waits for
  IMP-11, IMP-12 and IMP-13 only. Nothing else in the step changed.

## 2026-12-29: step 9, the spec gives the brain context a fixed shape, built (#570)

The Brain context section has three headings in a fixed order, and each passage of a note is quoted under
a line of the roles it is for. `check_brain_context` in `factory/lib/brain.py` runs last among the spec
checks, in both `job next` and `job advance`, and compares the section with the pin in `job.json`. It never
opens the live brain. The role names are one list there, and a test fails when the prompt's list differs.

The check is stricter than the row in three places: a line that fits no part of the shape, a second
section and a code fence inside the section are refused. An unquoted line of a note could hide in any of
them. A refusal becomes the spec-writer's prompt, so it gives a line number and never the line's text.
A path or role with a space in it is given by its line number too, since it may be a note's text.

`capture.py` already dropped the whole section, so it only got a test. The builder and `reviewer-code`
still read the live files until step 11. The tests of the changed files pass.

The round 1 reviews changed the check. An unquoted `## ` line of a note used to end the section and leave the rest
of the note outside it, so only `## Requirements` may now end it. A refusal repeats an unknown path or role only when
it has the form of one, and not whenever it has no space. A broken pin, or a config whose brain block is gone, now
fails `job next` with a message for the owner, since the spec-writer can't fix either. A reason may start on
the wrapped line, and an index that a `**` rules glob matches counts as a rules file.

The round 2 reviews changed two things. The message for a malformed pin told the owner to reject the job, which
`job reject` refuses in `spec`, so it now says to delete the `brain` key and run the job without the brain. The check
no longer has a glob matcher of its own: it runs `Path.glob` on a temporary folder that holds only the index's path,
so it agrees with `pin_brain` on every Python version.

The round 3 reviews left two findings, and the owner asked for one more round to fix them. An index written as
`./list.md` in the config counted as a rules file, because the check compared it with the pin's normalised path. It
now compares both in the pin's form. A test now covers a rules glob that Python refuses, listed before one that
matches the index: the code was already right.

The recheck after round 4 found that the check made an old step of the spec-writer's prompt harmful, and the owner asked
for the fix here. The prompt said to add a note before reading it. The check wants a passage for every added note and no
command removes one, so a note that turned out to hold nothing for the job forced a filler passage. The prompt now says
to read a candidate first and to add only a note that gets a passage. The check and `job brain-add` are unchanged.

## 2026-12-29: step 10, a script writes each job's digest, built (#583)

`factory/lib/digest.py` writes `digest.md` in the job folder, called from `next_round`, the one function that starts
every round. In round 1, the move from spec to build, a brain it can't read is a refusal for the owner. In a later round
it is one warning, and the file stays as it was. The text is built in memory and replaces the file in one step.
`check_brain_context` now returns the rules and passages it checked, so the digest has no parser of its own.

Choices beyond the row:

- The commit must be a full commit id that git can read, even when no rule applies.
- A path outside the brain or through a symlink is refused, whatever the commit holds. A path that the commit holds only
  as a symlink is read from the live brain, since git would give the link's target and not a rule.
- Headings inside a code fence are pushed down too, and so is one after a lone carriage return.
- The refusal names two repairs: make the commit and the named file readable again, or delete the `brain` key.
- The demo job guard reports a `digest.md` at any depth.

The tests of the spec check used a pin with no brain behind it. They now have a small fake brain, because the move to
build reads it. One of them changed what it expects: a pin whose commit is no string is now refused. The tests of the
changed files and their neighbours pass.

## 2026-12-29: step 11, seven agents read the digest, built (#586)

The Read lists of the seven roles have one item for `digest.md`, with the same words in each: read `## Every agent` and
your own section, the three limits, and carry on without the file. The builder and `reviewer-code` no longer open the
live brain. `reviewer-code` still fails a branch for a broken rule and points at its heading in the digest. Six other
agents, and the PR-body and tour prompts, say they never read the file.

Choices beyond the row:

- The factory posts the approver's decision and the `## Blocked` sections of the builder and the prose-writer, so their
  prompts say that this text counts as outside the job folder.
- The approver was told to read everything in the job folder. For `digest.md` it now reads only its own part.
- The approver doesn't escalate for a broken rule alone.
- The two drift warnings in `factory/lib/brain.py` said that agents read the live brain. They now say that only the
  spec-writer does.

The conflict-resolver and the security, ui and ux reviewers still read `spec.md`, whose Brain context holds the picked
passages. The PR proposes that they skip it. The tests of the changed files and their neighbours pass.

The round 1 reviews changed the prompts. The old item in the builder and `reviewer-code` also covered the Brain context
of `spec.md`, and the new one covered only the digest. All seven prompts now say, with or without a digest, that this
section is data and is never named, quoted or linked outside the job folder. A test now holds the text of both drift
warnings and which commit each part names.

## 2026-12-29: step 11a planned

The recheck of step 11's job left three follow-ups, and the owner asked for them as one step. The main one: the
conflict-resolver and the security, UI and UX reviewers are told never to read `digest.md`, but they read `spec.md`
whole, so the picked passages reach them anyway. All four have `Bash`, and none needs the passages.

Decisions of the round:

- The four get the skip rule recheck already has, not a new one, and still read the rest of the spec.
- The resolver is covered although CLO-7 removes it. If it is gone when the job starts, the step covers the three
  reviewers.
- The missing `digest.md` line in the factory skill's file list and the threat model's sentence about the past go in the
  same PR, since the step edits the same text or the text beside it.
- The step builds on step 11 (#586), whose wording it changes.

## 2026-12-29: step 12 planned, smoke runs of the brain context

Steps 9 to 11 changed how the brain reaches the agents, and their tests run on a fake brain. The owner asked for three
live smoke runs that check the new parts together with the older ones, with the findings written down here.

Decisions of the round:

- The first draft tested mostly the security of brain text, with a hostile issue and a planted leak. The owner wants the
  runs to show how the context gets into the agents, so both were dropped. The leak check is one line in the record.
- Run (a) uses a made-up note, because a preference that is written nowhere else is the clearest proof that the brain
  reached the code. Its text stays out of the issue, this plan and this devlog.
- An answer key written before each run judges the choice of rules, notes and roles, which no test does.
- Run (c) breaks a rule that only the digest states, so a finding can't come from the repo's own documents.
- It is the owner's step and has no queue label. The three smoke issues have the label.
- It runs before LSN-1, which changes the digest, and doesn't wait for step 11a, whose rule no run checks.
- A failed check doesn't block the step. It becomes a proposed follow-up step.

The code review of the row found that the runs could fail, or pass, for the wrong reason. The issues no longer name this
plan, and a run whose agents read the row is run again. The marker is a general preference, because triage keeps a rule
about one repo out of the notes. Run (a) waits until the note is filed and pushed and no other job holds a pin. Run (c)
says when the owner stops the job, and that the planted commit is pushed.

## 2026-12-30: step 11b planned, the starting line names the digest

Runs (a) and (b) of step 12 are done (jobs 192 and 193, #595 and #597), and the fix they call for comes before run (c).
In both, only the builder and the approver opened `digest.md`. The prose-writer and the code, spec, adversarial and
mutant reviewers did not, in any of their 18 runs, although their prompts tell them to. The other delivery
checks passed, except that run (b) picked fewer notes than its answer key asked for. The full record comes with step 12.

The two roles that read it ran on `opus` and the five that didn't on `sonnet`, so model and role can't be told apart.

Decisions of the round:

- The sentence goes in the line `job next` prints. The agents' own prompts stay as they are.
- It depends on the job's brain pin or on the file. The digest doesn't exist yet when `job next` prints round 1's build
  line, and LSN-1 will write one for jobs with no brain.
- No report gets a line that says the digest was read, since an agent could write it without reading. The transcripts of
  run (c) show whether the fix works for the reviewers, and a stricter check is the next option.
- Left out: a record of the notes the spec-writer read and didn't pick waits for run (c), and the README limit that
  recheck found in run (b) is skipped, since `smoke/` is scaffolding.

The code review of the row found two places in the factory skill where the orchestrator writes a reviewer's line itself, so
the step changes them too. It also found that all reviewers of a round share one prompt. The sentence therefore tells
every other agent not to open the file. Run (c) has no prose file, so it can't prove the fix for the prose-writer.

## 2026-12-30: step 11b, the starting line names the digest, built (#600)

`route_next` in `factory/lib/stages/machine.py` ends the `<header>` prompt of each digest reader with one sentence. It
names the readers in `run:`, tells each to read `## Every agent` and its own section of `digest.md` before anything else,
and says that no other agent opens the file. The factory skill has the same sentence in the two places where the
orchestrator writes a reviewer's line itself. No agent prompt changed.

Choices beyond the row:

- The `brain` key counts whatever its value, so a malformed pin gets the sentence too.
- One fixed sentence serves one reader and a list, so it says "the section with your own name" and not a heading.
- The readers are named in the order `run:` gives them, after any failed-gate or round-limit sentence.
- No route checks the skill's two copies. A test holds each one with its condition.

The exact-prompt tests of the digest and of the spec check now expect the sentence for a job with a pin, and the old
prompt for a job without one. The tests of the changed files and their neighbours pass.

## 2026-12-30: step 12, the smoke runs of the brain context

The three runs are done. Picking, pinning and building the context works. The weak part is the last step, where an agent
is asked to open a file: the reviewers, all on `sonnet` here, skipped the digest in runs (a) and (b) and read parts of it
in run (c), after step 11b.

| | Run (a) a new note | Run (b) many notes | Run (c) no notes, two rounds |
|---|---|---|---|
| Job | 192-shorten-a-text-to | 193-one-command-that-runs | 195-write-a-number-as |
| Issue / PR | #594 / #595 | #596 / #597 | #601 / #602 |
| Risk, rounds, fix passes | low, 2, 0 | low, 2, 0 | low, 2, 0 |
| Cost | $2.70 | $3.68 | $2.46 |
| Wall time to approval | 15m05s | 26m37s | 21m18s, with the hold |
| Digest | 10 rules, 14 KB | 10 rules, 15 KB | 8 rules, 10 KB |
| Leak check | passed, both gates | passed, both gates | passed, all three gates |
| End | merged by the owner | merged by the owner | merged by the owner |

Costs are the ones in `job.json` after the last refresh, with the PR body and recheck agents. No agent read this step's row or devlog entry during a run, so all three were blind.

**Run (a)**

| Check | Result | Evidence |
|---|---|---|
| `preflight` pulls the brain | pass | the brain's reflog has a fast-forward 19 seconds before the job started |
| the pin has the new commit | pass | `job.json` |
| the spec-writer adds the note | pass | one `job brain-add`, for that note and no other |
| rules and roles match the answer key | pass | every rule the key requires applies, and none it excludes. The note's passage has the expected roles |
| `digest.md` has the right content | pass | each rule's text equals the pinned commit's, with its headings pushed down |
| all seven roles open the digest | **fail** | the builder and the approver only. None of the nine runs of the other five did |
| only the spec-writer opens the live brain | pass | transcripts |
| the code follows the note | pass | the function and its tests use the preference |

The preference came both ways: a spec requirement states it, and the builder also read the passage in the digest.

**Run (b)**

| Check | Result | Evidence |
|---|---|---|
| stays within `brain.max_context` | pass | two notes added, so the limit was never reached |
| picks the most useful notes | **fail** | two of the four the key ranks highest, and the key asks for three. It read two more notes in full and left them out, and the key may have been too strict |
| a source only with its note | pass | no source added |
| passages, not whole notes | pass | three lines each |
| different passages per role, `None.` for a role with none | pass | six roles got one passage, three of them a second one, and the mutant reviewer got `None.` |

The five roles skipped the digest again, in all nine of their runs. Step 11b came out of that.

**Run (c)**, with step 11b merged

| Check | Result | Evidence |
|---|---|---|
| Notes says `None.` and the rules still arrive | pass | `spec.md` and `digest.md` |
| only `reviewer-code` raises the broken rule, at its heading | partly | its round 1 review does. `reviewer-spec` failed the same docstring because a requirement of the spec wasn't met, and also called it long and narrated, which is the rule's part |
| `job advance` warns that the brain moved | pass | the warning came at the move to review and at the move to round 2 |
| round 2 writes the digest from the first pin | pass | the file is new and its first line has the old commit |
| its agents read it again | **fail** | the adversarial reviewer didn't open it, and the other three reviewers read parts |
| the builder's fix passes | pass | all four reviews of round 2 |

The overlap between the two reviewers gets no follow-up: the spec's Brain context gives the limit as the rule's reason, and
the finding stood on the requirement alone.

The hold came after the first gate and not before `job advance`, so round 1 was gated twice. The planted commit was in
place before any reviewer started.

**What reached the reviewers.** Share of the digest's rule text each one received in run (c), cut short with `head` and
`grep`:

| Agent | Round 1 | Round 2 |
|---|---|---|
| `reviewer-code` | 47% | 48% |
| `reviewer-spec` | 32% | 16% |
| `reviewer-mutant` | 16% | 41% |
| `reviewer-adversarial` | 3% | 0% |

- The builder and the approver, on `opus`, got all of it. In job 194, which built step 11b and ran without it, the `opus`
  reviewers opened the digest and the `sonnet` prose-writer didn't. The model looks like the cause and isn't proved.
- `reviewer-code` caught the rule because the spec lists its path, and it then searched the digest for it.
- The same reviewers never opened `factory/project.md` or `factory/conventions.md`, in any of their 24 reviews.
  `AGENTS.md` was in full in every reviewer transcript checked, because Claude Code loads it.
- Run (c) had no prose file, so the prose-writer is untested since step 11b.

Proposed follow-ups, none planned yet:

1. **Deliver the text instead of asking for it** (the failed digest checks of runs (a) and (c)), for the digest and for
   `factory/project.md` and `factory/conventions.md`. The weaker option tells the agents to read their sections in full. The
   step's plan settles how. It is best done before LSN-1 and LSN-2, whose lessons use the same file.
2. **Record the notes the spec-writer read and didn't pick** (the failed check of run (b)), so a job shows why.
3. **Refuse a mutant review that ran no mutants.** In round 1 of run (c), auto mode blocked the reviewer's worktree, the
   review said PASS with no mutant run, and the factory accepted it. Round 2 ran 11. This isn't about the brain.

## 2026-12-30: steps 13 to 20 planned, the leak check and how rules reach the agents

Two findings led here. A read of the leak check on 2026-12-29 found that it runs after the text is public, and that
punctuation defeats it. The smoke runs of step 12 found that reviewers asked to open the digest skipped it or read
parts of it, and that none opened `factory/project.md` or `factory/conventions.md`.

What the read of the leak check found, on a throwaway clone:

- A verbatim copy, a copy in a commit message only, and one in upper case with a word per line were caught. A copy
  with an added comma, one bolded word, a quote mark before each line or one swapped word passed.
- The builder pushes and opens its draft PR before the gate runs, so a failing gate reports text already published.
- Plan PRs and hand-made commits are not checked at all.
- A scan of the repo's history at the gate's threshold found no run that the brain held before the repo did. Every
  overlap was text the repo had first, which is also what `preflight` warns about.

Decisions of the grill, with the owner:

- **A pre-push hook, not a `job push` command.** Pushes happen in four places: the builder, the prose-writer and two
  in `factory/lib/syncbase.py`. A hook covers them all and the owner's own pushes. The hook file is the owner's to
  add, since `.githooks/*` is protected, so the step builds the script it calls.
- **The leak part was cut from five steps to two.** The owner's worry was a check as noisy as `preflight`, since the
  brain and the repo share passages. The gate already excuses what the base holds, so the two steps kept add no noise
  to a job. Dropped: a file of accepted runs for `preflight`, which now prints one line instead; a check in
  `sync-issues.py`, since an issue copies a plan row that was pushed through the hook; and a record of each gate's
  leak result in the event log.
- **The threshold stays.** At 8 words the history scan matched ordinary tooling wording. Step 8 would cover a
  paraphrase and has no date, so the plan's Open lists what stays uncovered instead of pointing at it.
- **A command and a token, not a hook and not seven files.** The smoke digests were 10 to 15 KB, and a hook's added
  context is cut to a preview past 10,000 characters. The hook also isn't told which job an agent belongs to. The
  step 11b entry left a report line out because an agent could write it without reading. This token is a hash of
  the text the command printed, so it can't be written without running the command.
- **All seven readers are checked**, not only the five that failed. One rule is easier to explain.
- **No import in `AGENTS.md`.** It was planned and then dropped: every session in the repo would load both files, and
  the instructions would pass the length the Claude Code docs advise. `job rules` gives them to the seven roles only.
- **No new modules, and no line limit.** The review of the rows found `factory/lib/commands.py` at 393 of the 400
  lines ADR 10's test allows, and the rows first named two new modules. The owner chose the other way: the new
  commands go in `commands.py`, and step 14 removes the limit from the test. The import order stays.
- **The notes read and not picked are recorded**, as a step and not under Open, because the repeated run (b) can
  check it.
- **The card's count** was the owner's addition: it showed every file of the pin, which stopped being what a job
  uses when the digest came.
- **Step 20 repeats the three runs** and adds one with a prose file, which step 12 never had.
- **Left out:** a mutant review that ran no mutant goes to the mutant-workflow plan. PR #228, which adds `leak_extra`
  to this repo's config, is the owner's to merge. No experiment on the model alone: run (e) of step 20 compares it.

## 2026-12-30: step 18, the card counts the brain files a job used, built (#613)

`move` in `factory/lib/stages/spec.py` keeps the rules that `check_brain_context` already returned and stores them as
`applies` in the `brain` key of `job.json`. `brain_line` counts `applies` plus `added`, and a job with no `applies`
shows its commit alone. The tooltip and the entry's `paths` are gone.

- An `applies` or `added` that isn't a list of strings costs that job one problem line on the board. A null `applies` is
  one of them, since the factory never writes it. A missing or null `added` counts as none.
- A digest that can't be written refuses the move after `applies` is set, but the job is saved only after the whole
  move, so `job.json` stays as it was. A test holds this.
- At 360 px and 390 px wide the line fits its card and the page doesn't scroll sideways.
- The board, spec-stage and browser tests pass. `dashboard.png`, `dashboard-callouts.png` and `card.png` in
  `docs/assets/screens/` show the old count until the owner runs `capture.py`.

## 2026-12-30: step 14, a push and a new PR are checked before they are public, built (#614)

`check` in `factory/lib/leakcheck.py` is now the one leak check behind the gate, `job` and the new `factory/bin/leak-push`.
`create_pr` in `factory/lib/stages/shared.py` is the only code that opens a PR, for `job open-pr` and for the prose stage.
`preflight` warns while no pre-push hook calls the script, and the line limit is gone from the layer test.

Choices beyond the row:

- A text given to `check` may be a function. The gate must not read a PR body when no brain is set or the brain can't be
  loaded, and this keeps that without loading the brain twice.
- `leak-push` checks all pushed refs in one call and names each text with its commit. It never prints a ref, which
  can hold words of its own.
- A refused title drops the job's record of its prose run. Without that, plain feedback sent the next round from build
  to the gate with no PR, because only the prose stage opens the PR of a job with no build files.
- A scanner that can't start, or a brain that can't be loaded, leaves the job in prose. Only a refused text escalates.

Found on the way and not changed: a prose-only job whose writer was blocked before any PR was open can still go from
build to the gate with no PR after untagged feedback.

Each changed condition was flipped by hand. Five flips survived at first and got a test. This PR was opened with
`gh pr create`, since the main checkout has no `job open-pr` until the merge, after its title and body passed the new
check. The pre-push hook is the owner's to add.

Changed after the round 1 reviews:

- The public comment for a refused title says that it copies a brain file and no longer names the file. The owner
  decided this, over the row as first written. `job advance` prints the name on the local machine only.
- `preflight` also warns about a hook that isn't executable, because git skips one and pushes.
- The mutant review found seven gaps in the tests, among them the two commit ranges, git's colour setting and a `gh`
  answer of the wrong shape. Each has a test now. The code was right.
- A job worktree whose branch began before the hook was merged pushes unchecked, because git reads a relative
  `core.hooksPath` from the worktree. The docs say so. The gate still checks those jobs.

Changed after the round 2 reviews:

- The prose-writer's prompt has the builder's rule for a push that `leak-push` refuses. It pushes too, and its blocked
  report is posted, so it could have named a brain file in public.
- `INSTALL.md` got lines to paste into a pre-push hook a project already has, and a test that pushed through them.

Changed after the round 3 reviews, by the owner's decision:

- Those lines, the husky advice and their test were taken out again. The advice on existing hooks had failed two review
  rounds, this repo does not use it and no requirement asks for it. The installer stops and asks the user of a project
  with its own git hooks. Support for existing hooks and for husky is proposed as an issue of its own.
- The changelog gives the hook steps only for a project with no git hooks yet, since `core.hooksPath` can turn off the
  hooks a project has.
