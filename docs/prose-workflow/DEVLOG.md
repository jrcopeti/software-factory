# Prose workflow: devlog

## 2026-12-14: Prose workflow planned (steps 1 to 9)

Jobs 072 (step 34, #243) and 073 (step 34a, #245) built prose ownership, and both showed how the
round around it wastes work and breaks. 072 took six rounds, four of them on edge cases in parsing
the builder's markdown addendum. 073 took three, two of them on line breaks in `brief-add`
arguments, and every adversarial review raised the same open case: a `[prose]` criterion in a job
with no prose files is ticked by no one. The owner merged #245 without its round-4 brief, so its
three items (spec-time tag checks, no `checks.sh` from a prose-writer that made no commit, the
CHANGELOG contradiction) are still open. Both jobs are in the extraction DEVLOG
(`docs/extraction/DEVLOG.md`, 2026-12-14 entries).

Reading both jobs and `factory/bin/job` found more. `checks.sh` ran up to four times a round
(builder, its stop hook, prose-writer, gate), about 5.5 minutes each. The orchestrator learnt the
route by trying `advance` and reading the refusal. A gate failure caused by prose took two agents
to fix and used up a review round, and so did any other gate failure. The prose-writer ran every
round even with nothing to do. Every reviewer re-ran on a one-line prose fix. The prose-writer
wrote only what the brief named, so the stale #243 CHANGELOG entry went through.

The grill settled ADR 9: each round runs only the agents with work, `job next` is the one route,
review findings carry `[build]` or `[prose]` tags like criteria, the spec is checked by script
before build (tags, `Verify:`, owners), the stop hook's `checks.sh` run is reused by the gate for
the same sha, a gate failure is a fix pass inside the round, a prose-only round runs fewer
reviewers, and the prose-writer fixes claims the branch makes false. The legacy path for jobs
without `owners` goes, since none will run again. The owner chose three live smoke runs as the
proof, not steps 33 and 33a, which stay out of this epic. Glossary terms (Spec check, Finding tag,
Next, Fix pass) land with the steps that build them, through each step's prose-writer, since
`GLOSSARY.md` is a prose file.

A codebase-design review of the plan found that a fix pass would refuse the builder for the
prose-writer's earlier commits, blamed failures by `round_head` (so round-1 prose failures and
base-merge failures went to the wrong agent), respawned an idle prose-writer on every builder fix
pass, and left the owner's and the retry rule's moves with no route. So `job next` now covers every
stage and `advance <id>` takes what it picked, prose work means the writer's inputs changed since
it ran, a failure is pinned on the files changed since the last recorded PASS, and every transition
and `checks.sh` run goes to `events.jsonl`, which step 9 checks against the route table. Step 4
split into 4a (a read-only `next` with a parity test against today's `advance`) and 4b (the
switch-over), since the merged step 4 is the orchestrator that builds step 5.

## 2026-12-14: step 1 built (#258)

Step 1 (Legacy out) removes the path for jobs without `owners` from `factory/bin/job`:
`docs_brief_files`, `check_path`'s spaces mode, and the build.md `## Docs brief` route in
`advance build → gate|prose`, which now always goes through `route_owners`. The prose-edit
refusal and `brief-add` no longer point to build.md's Docs brief.

`advance` out of `build`, `prose`, `gate` or `review` now refuses a `job.json` with no `owners`
key, right after the legal-transition check and before any side effect, so `job.json` stays
byte-identical. The message names step 34 and tells the owner to reject the job and file the issue
again; `brief-add` uses the same message. `→ needs-human` and `→ merged` stay open, since `job
reject` works only from a waiting stage, so a legacy job can still reach `needs-human` and be
rejected, and a PR the owner already merged is still recorded.

The builder, prose-writer and factory skill prompts lost their sentences about jobs without
`owners`. In `tests/test_prose.py` the build.md Docs brief tests went, the rest moved to the owners
route, and a new test drives `advance gate` on a job with no `owners`. The fixtures in
`tests/test_resolve.py` and `tests/test_reviews.py` gained an `owners` key. The prose-writer drops
the Glossary's sentence about jobs without `owners`. `bash factory/checks.sh` passed before the
gate.

## 2026-12-14: step 3 built (#259)

Step 3 (Tagged findings) makes every reviewer start each numbered finding with `[build]` or
`[prose]`. The code, spec, security, UI and UX reviewers show `[build]` in their `## Findings`
layout and state the rule: `[prose]` only when the whole fix lies in an `owners.prose` file from
`job.json` that the finding names, everything else `[build]`. The adversarial reviewer puts the tag
before its PROVED or REASONED marker under `## Caused by this change`. Its pinned brief is
unchanged, since the rule sits in its `## Write review-adversarial.md` section.

`malformed_reviews` in `factory/bin/job` now returns each malformed reviewer with a reason: no
verdict on the first line, or a `VERDICT: CHANGES` review with no numbered finding, a finding whose
tag isn't exactly `[build]` or `[prose]`, or a `[prose]` finding that names no `owners.prose` file.
The refusal from `advance review → approve|build` and the `needs-human` escalation both print the
reason, and the factory skill passes it to the reviewer on resume. `reviewer-spec` also re-checks
every `[prose]` criterion and reads the `owners.prose` files for claims the round's diff makes
false, every round.

New tests in `tests/test_reviews.py` drive `job advance` on an untagged finding, a `[docs]` tag, a
`[prose]` finding naming no prose file and a CHANGES review with no findings, each refused with
`job.json` unchanged. Valid `[build]` and `[prose]` findings advance to `build`, an all-PASS round
advances to `approve`, an adversarial `[build] [PROVED]` finding is well formed, and `needs-human`
is allowed while a tag is bad. The builder wrote the `GLOSSARY.md` Finding tag entry, since the
main checkout's local `factory/config.json`, which `advance` reads, doesn't list `GLOSSARY.md` in
`prose_paths`, though the committed one does.

The adversarial review found that a numbered line or a `## ` heading pasted in a code fence was
read as a finding or as the section's end, so the findings scan now indents fenced lines first.

The next adversarial review found that any fence marker flipped the scan, so a `~~~` line inside a
backtick fence closed it and a line starting with inline triple backticks opened one. The scan now
follows CommonMark: a fence closes only on a bare run of its opening character, at least as long.

## 2026-12-15: step 2 built (#260)

`advance spec → build` now runs `check_spec_criteria` in `factory/bin/job` after the `## Files`
and Docs brief checks and before `owners` is set. It reads `## Acceptance criteria`, skips lines
inside code fences, and treats each numbered line as an item running to the next one, so a
wrapped criterion's continuation lines belong to it. It refuses an empty section, an item whose
tag isn't exactly `[build]` or `[prose]` (naming the number and the tag found, or none), an item
with no `Verify:`, a `[prose]` item when `## Files` has no prose file, and prose files with no
`[prose]` item (naming the files). Every refusal comes before anything is saved, so `job.json`
stays byte-for-byte unchanged. `CRITERION`, `TICK`, `unticked`, `require_ticked` and `job owners`
are unchanged.

New tests in `tests/test_spec_check.py` drive `job advance` on a missing tag, `[Prose]`, `[docs]`,
`[prose]` with no prose file, prose files with no `[prose]` criterion, a criterion with no
`Verify:` and an empty section, each refused with `job.json` bytes unchanged and the stage still
`spec`. A spec meeting every rule advances to `build` and saves `owners`, and a `Verify:` on a
wrapped line counts while a numbered line in a fence isn't an item. The `OwnersTest` spec fixture
in `tests/test_prose.py` moved to tagged criteria with `Verify:` clauses. The spec-writer prompt,
the factory skill, the `GLOSSARY.md` Spec check and Criterion tag entries and the CHANGELOG state
the new rules. The builder wrote the GLOSSARY and CHANGELOG lines, since neither is in the live
`prose_paths`.

The adversarial review found that a leading tag with a space inside, such as `[ prose]`, was reported
as "tag none". The refusal now names the whole bracketed token, and a test covers it.

The next adversarial review found that a `## ` line in a code fence ended the criteria section early,
so later criteria went unchecked. The check now unfences the spec before cutting the section.

## 2026-12-15: step 4a built (#261)

`factory/bin/job next <job>` prints `stage:`, `run:` and `prompt:` for a job and changes nothing.
One route function, `route_next`, holds today's routing from `advance`'s checks and the factory
skill's "Advancing a job" rules: what each stage moves to, which agent or script runs there and the
one prompt line, with the literal `<header>` token. The build, prose and intake checks are
read-only copies of `advance`'s, without its `git fetch`. `route_owners` is split so its checks
(`check_owners_route`) run without the `brief-add.md` write, and `advance` keeps its code and
behaviour. `next` reads `job.json` without taking the job's lock, so it writes no `.lock` file.
An approved job names `resolve-check` only while its `small_conflict` has no `merge` key, as
`job queue` does, since a recorded merge has already been judged.

A `ParityMixin` in `tests/harness.py` runs on every `job advance` call in `TransitionTest`,
`NoMergeTest`, `BranchNameTest`, `ProseTest`, `ProseConflictTest`, `OwnersTest` and `ResolveTest`.
Before the call it runs `job next`, then tries every other non-exempt target from `TRANSITIONS` and
asserts a refusal with `job.json` unchanged. After it, it asserts the named target was accepted.
The exempt list sits in the mixin, one comment per entry. New tests in `tests/test_next.py` cover
each state in the spec through the CLI, asserting the three lines, `job.json` bytes, no file
written in the job folder, only read-only `gh` calls and no origin ref moved, then advancing to the
named stage. A guard test patches the route to name `gate` where `prose` is right and asserts the
parity check fails. The probes make the three parity test files slower. The builder wrote the
GLOSSARY Next entry and the CHANGELOG line, since the main checkout's local `factory/config.json`,
which `advance` reads, lists neither in `prose_paths`, though the committed one lists `GLOSSARY.md`.

The adversarial review found that the mixin keyed the `review → needs-human` exemption on `next`
naming reviewers in `run:`, which the no-owners rule replaces with `none`, so a job with no
`owners` and a missing review was probed and escalated. The mixin now reads the review files for
a missing one, a first line with no verdict or an untagged CHANGES finding, and two tests cover it.

The next adversarial review found that this copy of the malformed-review rule skipped code fences,
so a review malformed only once its fences are read as code was probed. The mixin now runs `job`'s
own `missing_reviews` and `malformed_reviews`, exec'd from the test repo's copy, and two tests cover
a fenced-only finding and a fenced heading before the real section.

The third adversarial review found that the mixin read `factory/jobs/<arg>/job.json` with the raw
argument, so `advance` by issue number crashed with `FileNotFoundError` before any check ran. After
the owner's feedback, the mixin resolves the argument once with `job`'s own `resolve`, from the same
exec'd module, reads state and runs `next` and the probes with the resolved id, and keeps the
original argument for the real `advance`. Two tests cover an accepted and a refused move by issue
number.

The fourth adversarial review found that an unknown job or issue number now stopped the test with
`SystemExit` from `resolve`'s `die`, so the CLI's refusal never came back. The mixin now passes
such a call straight to the real `advance`, and two tests check its `no job` refusal.

The owner's review of the PR found routing bugs that the parity check couldn't see, because
`advance` accepts the same moves. A build fix round now runs the builder until the branch has a
commit after `round_head`, instead of reading the last round's `STATUS: READY` as done, and its
prompt names the feedback, reviews or gate failure it fixes. An approved job with a recorded small
conflict follows the skill's Resuming order: a dirty or mid-merge worktree runs nothing, an
untouched HEAD respawns the conflict-resolver with the rebuilt `SMALL-CONFLICT` line, and only a
new commit runs `resolve-check`. A failed `gh` or `git` call raises `ToolFailed`, so `next` exits
non-zero with the error instead of printing it as a prompt. The gate reports an unpushed resolver
merge before it looks at `checks.md`. A missing `build.md` or `prose.md` gets the round prompt.
`next` reads the branch on origin with `git ls-remote`, so a push from elsewhere is seen without a
fetch. New tests in `tests/test_next.py` cover each fix and the no-owners, stale-gate, approve and
accepted-merge routes. The GLOSSARY Next entry now says the stage may be the current one and that
the prompt can be `none` or a note.

The next adversarial review found that a status file left from an earlier round still decided the
route: feedback on a blocked build went back to `needs-human`, and a later prose round read the last
round's prose.md. A `STATUS: BLOCKED` build.md now counts only when it was written after the files
that began the round (spec.md, the feedback, round n-1's files). A prose.md counts only when it
is newer than brief-add.md, any resolver report and round n-1's files. Otherwise the agent runs
with the round prompt. Three tests cover it.

## 2026-12-15: step 4b takes the findings deferred from #261

The #261 review of step 4a deferred six findings to step 4b, because 4b's switch-over removes them.
The 4b row now covers them. `advance` and the route function call the same build, prose and spec
check, so 4a's read-only copies don't outlive it. `ParityMixin` and its guard test go, since
`advance` itself refuses any target `next` didn't pick; the test files that never used the mixin
stop mattering for the same reason. `job next` keeps the small-conflict resume order and the
unpushed resolver merge at the gate, which SKILL.md loses in 4b(e), and tests pin its printed
lines for both. The Docs row checks that the GLOSSARY Next entry still holds. The mixin's exempt
list had one move the plan's Decisions and ADR 9 left out, `needs-info → intake` when `job queue`
sees the author's reply; both now list it, so 4b doesn't refuse a re-queue.

The sixth finding came after round 7 of job 077: a manual `advance needs-human build` with no
feedback still routed to needs-human, because a BLOCKED `build.md` stays current until a newer
spec, feedback file or previous-round file exists. The owner chose `job feedback` as the only
unblock, which the plan's Decisions already list as the move out of needs-human: `advance
needs-human build` is refused unless a feedback file is newer than the job's last move into
needs-human in `events.jsonl`, whatever caused it, so an unblock always leaves a record. Letting a
manual advance count as the record was the other option.

The owner also took `GLOSSARY.md` out of `prose_paths`, as `CHANGELOG.md` was in #257, so from 4b
on the builder writes GLOSSARY rows and the prose-writer writes only files still in `prose_paths`.
The planning entry above says glossary terms land through the prose-writer, which no longer holds.

## 2026-12-15: step 4b routes every move by job next (#263)

`job advance <id>` now takes the stage `job next` picks, and `job advance <id> <stage>` refuses any
stage `next` didn't pick, printing `next`'s `stage:`, `run:` and `prompt:` lines. The exempt moves
live in one list in `factory/bin/job`, one comment each: `→ merged`, `job reject`, `job feedback`
back to build, `approved → needs-human`, `needs-info → intake`, and `review → needs-human` while a
review is still missing or malformed. The owner's commands and `resolve-check` call `advance()`
directly; `resolve-check` now takes each of its three moves from the route function instead of
picking its own. The build, prose and intake → spec checks exist once, and `advance` and the
route call the same function. `advance` keeps only the side effects.

The route follows ADR 9. A READY build goes to prose only with prose work: round 1, a round after a
review with a `[prose]` finding, or a `brief-add` entry the writer hasn't been given. `start_prose`
records the round and the number of `brief_add` entries in `job.json` `prose`, so a builder fix pass
never respawns an idle writer. A review whose findings are all `[prose]` goes `review → prose`, a
new transition that starts the round, records `prose` and writes `brief-add.md`; any `[build]`
finding goes to the builder, and the round limit sends CHANGES to needs-human whatever the tags.

Every move `advance()` saves appends one line to `factory/jobs/<id>/events.jsonl` (`at`, `kind`,
`from`, `to`, `round`). Its only reader is the unblock rule: `needs-human → build` needs a feedback
file newer than the last move into needs-human. A job parked before this shipped has no such
line, so `job advance` refuses and names `job feedback`, which keeps today's newer-than-decision.md
rule.

SKILL.md's per-stage sections became one loop: `job next`, then `job advance <id>` when the stage
changes, then what `run:` names with the prompt. It keeps the retry budget, the reviewer rules, the
approve, pr-body, pr-tour and auto-merge steps, and the small-conflict steps; **Resuming.** now
runs `job next`, which carries the small-conflict resume order. `ParityMixin` and its guard test
went, since `advance` itself refuses what `next` didn't pick. Fixtures that relied on prose in every
round now add a `brief-add` fact or expect the gate, and the review and escalate tests read the
route's refusal. `bash factory/checks.sh` passes.

The adversarial review of round 1 found two gaps, both fixed in round 2. A BLOCKED build could lose prose
work: rule (A) looked only at round 1 and round n-1, and feedback always starts a new round. Now the
writer runs when it has never run, or when any review since its last round has a `[prose]` finding.
`resolve-check` printed "gate → gate is not a legal transition" when the gate wrote no verdict, and it
prints "run the gate first" again.

The owner's review after round 2 sent the job back for round 3. `resolve-check` stranded a job
whose gate wrote no verdict: it stayed in gate with `small_conflict` and no merge, and `job next`
called it gated but unpushed. Now `job next` names `job resolve-check` there, and `resolve-check`
runs the gate again from gate. `save` appends the event before it writes `job.json`, so a move
that can't be logged isn't made, and a torn `events.jsonl` line is refused with its line number
instead of a traceback. ADR 9 and this plan's Decisions now state rules (A) and (B) as the code
has them, and drop the `job sync-base` exempt move, which the code never had. New tests cover a
handled `[prose]` finding, two parks in needs-human, and the intake, spec, approve and approved
refusals that `ParityMixin` used to check.

Round 3's adversarial review found two more `events.jsonl` gaps, both fixed in round 4. A line that
isn't UTF-8 now gets the same line-numbered refusal as a torn one. `save` also adds the missing
final newline before it appends, so a move never lands on a hand-edited last line.

## 2026-12-15: step 5 built (#264)

The builder's stop hook now runs `checks.sh` on every stop, including one with `stop_hook_active`
set, and appends a `kind: "checks"` event to the job's `events.jsonl` with the full sha, the checks
key, the exit code and `source: "hook"`. It records only when the worktree is clean and `HEAD`
doesn't move during the run. The key is a sha256 over the main checkout's `checks.sh` and the
values of the top-level `config.json` keys it names as whole words. `gate <id>` reuses the last
recorded PASS for the worktree's `HEAD` and the current key, skips lines that aren't JSON, and
otherwise runs `checks.sh` and records it with `source: "gate"`. It always runs the protected-path
check, and the leak check when `brain.path` is set, and `checks.md` and `checks.log` say when a run was reused and for which sha.

The builder prompt drops the READY-while-failing exception and the stop-again rule and runs only
the tests it touches; the prose-writer never runs the full suite. All 11 agents with Bash now wait
for a command that is still running before they hand back. Eleven new tests in `tests/test_gate.py`
drive `gate` and `gate --hook` with a fake `checks.sh` that counts its runs. `bash factory/checks.sh`
passes.

Round 1's reviews found two gaps. The code review found that a `git` failure while recording made
a stop with `stop_hook_active` exit 2, so the builder could loop; round 2 lets that stop end with
exit 0 on a git or file error, with a test for a missing worktree and one outside any repo. Checks events'
`at` now has microseconds, as the advance events do. The adversarial review found that with the
READY-while-failing exception gone, a build whose tests only turn green after a prose edit (a new
config key pinned by `tests/test_readme_config.py`, say) ends BLOCKED instead of reaching the
prose-writer. The spec drops the exception on purpose, so the prompt stays; such jobs block until
step 6 routes a prose-only gate failure to the prose-writer.

Round 3 followed the owner's feedback from a second review of #264. A failure to write
`events.jsonl` no longer costs a finished run: the gate and the hook print a stderr line and still
give their verdict, and a stop with `stop_hook_active` says when its run wasn't recorded. Eight
more tests pin the sha match, the protected-path check on a reused pass, a run that commits or
leaves a file, exit values that aren't the integer 0, unreadable lines before a pass, the restored
final newline and an unwritable `events.jsonl`.

## 2026-12-16: step 6 built (#266)

A gate failure is now a fix pass inside its round. `job next` pins it on the files changed between
the last commit with a recorded `checks.sh` PASS under the current checks key and the failed commit,
or the merge base when there is none. A line whose sha isn't 40 lowercase hex never reaches `git`.
When every changed file is in `owners.prose`, the new `gate → prose` move hands the fix to the
prose-writer in a new `fix` mode. Anything else, or no change at all, goes to the builder.
`job.json` records `fix: {head, passes, rerun}`, and `next_round` clears it. The failure that would
start pass `max_fix_passes + 1` goes to needs-human, and `round_limit` no longer applies to a gate
failure. One re-run of the failed commit is allowed per round, for a flaky failure. During a fix
pass the builder's prose-edit check starts at `fix.head`, so the writer's earlier commits in the
round don't refuse it. `checks_key()` moved to `factory/bin/checkskey.py`, which `gate` and `job`
both import. Step 34a's gate-failure `brief-add` rule and its tests are gone.

A brief-mode prose run inside a fix pass (the builder's fix added a `brief-add` fact) keeps the
usual prose prompt. Only a `fix`-mode run gets the fix-pass prompt. Twenty new tests in
`tests/test_fix_pass.py` drive `gate` and `job` with a `checks.sh` whose result depends on the
worktree, and the gate-failure tests in `test_next`, `test_prose` and `test_resolve` now expect a
fix pass in the same round.

Round 1's adversarial review found that a deeply nested line in `events.jsonl` made `json` raise
`RecursionError` on Python 3.12, which crashed `job next` instead of skipping the line. Round 2
skips it in the pin and in the gate's reuse lookup, which had the same crash, with a test.
Round 2's adversarial review found that a re-run moved to `gate` with the earlier FAIL for the same
commit still in `checks.md`, so a `job next` before the gate ran sent the job back to the builder.
Round 3 sets that `checks.md` and `checks.log` aside as `checks-rerun.*` on the move, so the route
runs the gate again.

Round 4 followed the owner's feedback from an extra review of #266. The pin now skips a PASS on the
failed commit itself, so a leak or protected-path failure in a prose file goes to the prose-writer
instead of always to the builder. `fix.rerun` records who used the re-run, `build` or `prose`, and
only that agent is refused a second one. The fix prompt names the commit the pin compared against.
`job` refuses a missing or malformed `max_fix_passes` by name, and `preflight` fails on a repository
that isn't SHA-1, since the pin only takes 40-hex shas. New tests cover a prose fix pass end to
end, the prose-side re-run, `advance` to a stage the pin didn't pick, fix pass 2, a PASS on a
commit a force-push dropped, and file order.
Round 4's reviews found that keeping only the first agent's name let the prose-writer re-run the
same commit without limit after the builder's re-run, since a re-run never counts as a new pass.
Round 5 makes `fix.rerun` a list of the agents that re-ran, so each gets one re-run per round, with
a test that loops the `brief-add` path twice.
Round 5's code review found ADR 9 still giving one re-run and `max_fix_passes + 2` gates per round.
Round 6 updates the ADR to one re-run per agent and `max_fix_passes + 3` gates, and adds an Open
entry for row 6 (d)'s "once per round".

## 2026-12-16: step 6a built (#268)

`job feedback` on a `needs-human` or `approved` job now renames `decision.md` to `decision-<round>.md`
in `advance`'s feedback branch, after the feedback-freshness check and before `next_round`, the same
way the `approved → gate|prose` branch already did. With the old file left in place, `job next` in
`approve` read its stale first line: an `ESCALATE` sent the job straight back to `needs-human` and an
`APPROVE` to `approved`, so the approver never ran. Job 080 hit this after the owner's feedback and
was fixed by hand. Two tests in `tests/test_next.py` send an escalated and an approved job back with
`job feedback`, check the old decision is set aside, and drive the next round through gate and
review to `approve`, where `job next` names the approver. Both fail without the fix.
Round 1's adversarial review found that a `gh` or `git` failure during the move left `decision.md`
already renamed, so every retry of `job feedback` on an `approved` job crashed. Round 2 renames it
only after those calls, with tests for both stages, and points `builder.md` at `decision-<N>.md`,
since the feedback-round builder no longer finds `decision.md`.
Round 2's adversarial review found the same crash when the `events.jsonl` append in `save` failed,
which runs after the rename. Round 3 makes the feedback check fall back to the newest set-aside
`decision-<N>.md` when `decision.md` is gone, with a test for a retry after a failed append.
Round 3's adversarial review showed the refused move still renamed `decision.md`, and an `approved`
job left that way crashed `resolve-check` on a small conflict. After the owner's feedback, round 4
queues the rename in `advance` and makes it in `save`, after `job.json` is written, so a refused move
renames nothing, and drops round 3's fallback. Two tests cover a refused save and the conflict path
after it; both fail on round 3's code. The same order in the `approved → gate|prose` branch is left
as an Open entry in PLAN.md.

## 2026-12-16: step 7 built (#269)

`job next` and `advance gate → review` now pick the round's reviewers instead of naming every routed
one. Round 1, and a round that changed a file outside `owners.prose` since `round_head`, get every
routed reviewer. Any other round, including one where the builder committed nothing, gets `spec`
plus each reviewer whose last-round review said `VERDICT: CHANGES`, so an unfixed `[build]` finding
is always checked again. `job.reviews` holds the picked set, and `sync`, `missing_reviews`,
`malformed_reviews`, the current round's `review_tags` and the review retry list read it through
one `round_reviewers` helper, so `review → approve` passes with only the picked reviews. The
base-merge rule from `round_prose_files` moved into a shared `not_from_base` helper, so the pick and
the prose check drop the same merged-in files. Two calls the plan didn't spell out: an empty
`job.reviews` means every routed reviewer, so a job saved before this change can't approve with no
review, and a resolver's merge round is measured from `small_conflict.head`, the head before the
merge, so a conflict settled differently from the base gets every routed reviewer while one that
took the base's version doesn't. `tests/test_fewer_reviewers.py` drives each case through
`job next` and `job advance`.
Round 1's adversarial review found two gaps. A resolver round whose gate failed on the merge commit
lost `small_conflict`, so a later prose-only fix got `spec` alone; `resolve-check` now keeps it with
`merge` set. And after any base merge, a code file the branch deleted or reverted to the base's
version was dropped as merged in; the base-merge rule now drops only files the merge itself changed,
for the pick and for `round_prose_files` alike.
Round 2 also changed one assertion in `tests/test_resolve.py`, which expected `small_conflict` gone
after a failed gate on the merge commit. Round 2's adversarial review found two more gaps: a resolver
that kept the branch's side of a code conflict left no change since `small_conflict.head`, and a
builder's revert of reviewed code was dropped when a later base merge landed the file on the base's
version. Round 3 adds the conflicted files to a resolver round's paths, and the base-merge rule keeps
any file a non-merge commit of the branch touched in the span.
Round 3's adversarial review found two more, and the owner's feedback asked round 4 to fix both: the
branch's own commits were listed without `-z`, so a file whose name git quotes (non-ASCII, `"`) never
matched and its revert still counted as merged in; and a round after one that ended without reviews
(at the gate or blocked) could get `spec` alone for code no reviewer read. Round 4 reads that list with
`-z`, and names every routed reviewer when round n-1 has no review file.
Round 4's adversarial review found that a builder could undo reviewed code inside its own merge
commit of the base, in a file the base never touched, and the round still read as prose-only. Round 5
drops a merged file only when the base side also changed it since the merge base, which also covers
the same gap in `round_prose_files`.
Round 5's adversarial review passed and named one case the spec allows: a base merge that keeps the
base's version of a file both sides changed drops the branch's reviewed change, and the round can
get `spec` alone. The owner put it in the plan's Open list.
Round 6 follows the owner's PR review. `review → approve` now refuses when HEAD isn't the commit
the round's `checks.md` gated, so code pushed during review can't reach approve under a reduced
pick. The resolver round is marked by `small_conflict.round`, set when `approved → gate|prose`
starts it: before, `small_conflict.merge == round_head` also matched the round after it, whose
`round_head` is still the merge commit, so that round counted the conflicted files again and got
every reviewer. New tests pin that an old job in `review` with empty `reviews` needs every routed
reviewer, and that a review file from a reviewer the round didn't pick is ignored. Existing tests
that advance `review → approve` now write a `checks.md` for HEAD. The dashboard still draws every
routed reviewer's chip, now an Open entry in the plan.
Round 6's adversarial review found that refusal a dead end: `job next` still named `approve`, and
no other move out of `review` was allowed. Round 7 makes the route agree: with every review passed
and HEAD past the gated commit, `job next` and `advance` pick `needs-human`, and the decision names
the gated commit.
Round 7's adversarial review found the pushed code could still reach a reduced pick: with a CHANGES
review the job went on to prose or build, and after `job feedback` the next round started at the
pushed commit, so its pick saw no code change and named `spec` alone. Round 8 names every routed
reviewer when a round doesn't start at the commit the last round's gate passed.

## 2026-12-16: step 8 built (#270)

In brief mode the prose-writer now reads every file in `prose.files` for claims the branch diff
makes false and fixes each one even when the Docs brief doesn't name it, with only supported claims,
and lists each fix under `## Changes` in `prose.md`. The wording matches `reviewer-spec`'s "makes
false", so the writer's duty and the reviewer's read the same. Conflict mode stays reword-only, and
`factory/conventions.md` Public prose states the rule in one bullet. A new test in
`tests/test_prose.py` pins the rule in brief mode, its absence from conflict mode, and the
conventions bullet. `CHANGELOG.md` was the builder's, not the prose-writer's: the step's row said
the Docs brief would ask the prose-writer, but `CHANGELOG.md` isn't on `prose_paths`. The #243 and
#245 Changed entries no longer mention the addendum, which stays only in the #245 Upgrading line.
Other stale Unreleased lines without "addendum" were left for a small CHANGELOG cleanup: the #245
sentence that every round goes through the prose-writer, and the #220 entry about a `## Docs brief`
in `build.md`.
Round 1's adversarial review found the test still passed with the rule moved out of brief mode into
the section every mode reads, and that the #243 rewording dropped a fact that still ships. Round 2
reads brief mode from its own heading and fails on a "makes false" anywhere else in the prompt body,
and the #243 entry again says a `job brief-add` for a prose file the spec missed adds it to `owners.prose`.

## 2026-12-18: follow-up steps 9 to 18 planned

The owner asked for every Open item to be checked against the code and the jobs run since step 5.
Reading `events.jsonl` for jobs 079 to 102 showed a fault that wasn't on the list: of 58 gate runs
none reused a recorded PASS, and 49 ran `checks.sh` on a commit and key the stop hook also passed,
about 4.7 hours of repeated runs. In job 098 the builder's `SubagentHandback` call delivered its
report at 18:36:54, the orchestrator moved the job to `gate` at 18:37:11, and the hook's record was
written at 18:38:51. The report reaches the orchestrator before the stop hook starts, so the gate
always began first. No hook run failed in those jobs.

The same jobs showed that no round ran fewer reviewers than round 1, that none of 54 findings was
`[prose]`, and that none of the feedback on jobs with prose files was about prose only. Jobs 087,
090, 091, 092 and 098 ran build-only in one round, and 094 and 100 ran builder, prose-writer, gate
and reviewers in one round. The first prompt of each of the 103 spec-writer spawns was read: 13 of
them, in jobs 037 to 071, said `Branch: see job.json`, because the header was written before the
`intake → spec` move created the branch. None since job 072 did.

The grill settled these:

- The hook's run goes and the gate is the one runner (step 9). A lock that made the gate wait for
  the hook was turned down: on a hook failure the builder would go back to work in the worktree
  the gate was waiting to check.
- A recorded run needs a tree git can vouch for (step 10). Running the checks in a fresh worktree
  of the commit was turned down, because a target project's checks need its installed dependencies.
- The approve stage ignores a `decision.md` older than the round's reviews (step 11).
- An unreadable PR body gives no verdict, and the orchestrator retries the gate once (step 12).
- Feedback is routed by tag, and all-`[prose]` feedback skips the builder (step 14). The owner
  asked for this one; the jobs so far gave no case of it.
- The smoke runs stay three live runs, on copies of real files under `smoke/`, and move to the end
  as step 18. Issue #256, filed for the old step 9, becomes the new step 9 when the issues are
  synced. The owner adds the queue label to it by hand, since the sync never adds the label to
  an existing issue.

Open is cut to the two items that need jobs in a container: the forged checks record and the
process left running during a checks run. The rest went four ways:

- Steps 9 to 15 close the items they were written for. Step 15 covers the spec-writer only: the
  retry line a reviewer gets on its first spawn stays, because the rule that sends a missing
  review to `needs-human` reads it, and SKILL.md already gives a first spawn the usual header.
- Two faults that only show in a round with fewer reviewers became steps 16 and 17: a base merge
  that drops the branch's change, and the dashboard's chips. No such round has run yet, but step 14
  makes one reachable on purpose.
- Three needed no work: the `gh pr list` calls (up to three, on the one move that first records
  the PR, none after), the in-memory `_moves` queue (each `job` command is one process), and step
  6's re-run wording (ADR 9 already says one re-run per agent, and a done row isn't reworded).
- Four were notes, not work: the claim-preservation check (an idea for a later epic), SHA-256
  support (`preflight` refuses such a repository), a smoke run that forces a `[prose]` finding (no
  run can, and step 4b's tests cover the route), and ignored files in the gated tree, which step
  10 writes into the threat model.

## 2026-12-18: step 9 built (#339)

The builder's `hooks:` block is gone from `.claude/agents/builder.md`, and `factory/bin/gate` lost its
`--hook` mode, so `gate --hook` now falls through to the usage error and exits 2. The builder's
`## Test` section says the gate runs the full `checks.sh` after the builder hands back, and still
says "never the full `checks.sh`". `gate <id>` records and reuses runs as before: it records each
of its own runs on a clean, unchanged worktree and reuses a recorded PASS for the same sha and key,
from any source, so an older job's hook record still counts. In `tests/test_gate.py` the hook
helper, the transcript and the three `test_stop_hook_active_*` tests went, and
`test_gate_reuses_hook_pass` became `test_second_gate_on_a_commit_reuses_its_pass`. Every other
record test gets its record or its run from a gate, and the dirty-worktree test is now
`test_gate_on_dirty_worktree_records_nothing`. A new `GateTest` test checks that `gate --hook`
exits 2 with a usage that no longer lists it. `CHANGELOG.md` was the builder's, as in step 8: a
new Changed entry and Upgrading line, and the #264 entry now credits the gate with recording runs.
The step's Docs to update row (README, threat model, ADR 2, ADR 9), plus the stale hook sentence
in `templates/README.md`, went to the prose-writer.

## 2026-12-18: step 10 built (#349)

`factory/bin/gate` now runs every git call with `-c core.fsmonitor=false`, so a monitor hook that
reports no changes can't make an edited tree look clean. A new `hidden_state` reads
`git ls-files -v -z` for files marked skip-worktree (`S`) or assume-unchanged (a lowercase tag) and
`core.sparseCheckout` from the worktree. When any of these apply, the gate skips the recorded-PASS
lookup, runs `checks.sh`, records nothing, and `checks.md` says the run was not recorded, names
each reason and lists up to ten marked files. `recorded_run` also checks the marks before and after
the run, so a run that marks a file records nothing. A clean, unmarked tree records and reuses as
before. `ChecksRecordTest` gained seven tests: for skip-worktree, assume-unchanged and sparse
checkout, one that no event is written and `checks.md` names the reason, and one that a recorded
PASS is not reused; and one with an fsmonitor hook that hides an edit. All seven failed against the
old gate. `CHANGELOG.md` has a Fixed entry. The threat-model text (when the gate records and
reuses, and the residual risk of ignored files) went to the prose-writer.

## 2026-12-18: step 15 built (#351)

`route` in `factory/lib/stages/spec.py` now returns the spec-writer's `<header>` prompt when the
job folder has no `spec.md`, before any spec check runs, so the first spec-writer of a job no longer
gets "spec.md doesn't exist". A `spec.md` that fails the check still gets its refusal, and `move`
and the checks in `owners.py` are unchanged. SKILL.md's Spawning agents section now says the header
is filled from `job.json` after `job advance` has made the move, because the `intake → spec` move
creates the branch and the worktree. Its Retries rule spawns a spec-writer that returns with no
`spec.md` once more with `<header>`, then stops the job and tells the owner. `tests/test_stage_spec.py`
gained three tests: `job next` right after `advance` moves a routed job into `spec` (it fails without
the early return), the refusal for an untagged criterion, and `advance <id> build` refused with no
`spec.md`. A new `tests/test_skill_factory.py` class finds both SKILL.md rules. `CHANGELOG.md` has a
Fixed entry.

## 2026-12-18: step 11 built (#350)

In `factory/lib/stages/approve.py`, `route` now reads `decision.md` only when
`written_this_round` finds it newer than every `review-*.md` in the round's folder. An older one
counts as absent, so `job next` names the approver and `job advance` to `approved` or
`needs-human` is refused with `job.json` unchanged. With no reviews in the folder, `decision.md`
counts as fresh, as before. In `factory/lib/stages/waiting.py`, the `approved → gate|prose` move
now queues the `decision.md` rename with `rename_after_save`, so it happens only once `job.json`
is saved. A failed label call during `job resolve-check` leaves `decision.md` in place, and a
second `resolve-check` moves the job on. `tests/test_stage_approve.py` gained `FreshDecisionTest`:
a stale `APPROVE` and a stale `ESCALATE` that run the approver again, a fresh one of each that
routes as before, and a fresh `APPROVE` with an escalate path that still asks for the rewrite.
`tests/test_cmd_resolve_check.py` gained a test of the failed label call and the second run. The
stale-decision tests and the resolve-check test failed against the old code. `CHANGELOG.md` has a
Fixed entry.
The refusal the user sees for a stale decision is the route mismatch ("next picks approve, not
approved", run: approver), not a message naming `decision.md`, because `job advance` checks the
route before the move.

## 2026-12-19: step 17 built (#352)

`factory/dashboard.html` now draws the reviewer chips a round picked. `roundVerdicts` works out
the reviewers once and `roundRow` draws the same set. The current round at `review`, `approve`,
`approved`, `needs-human` or `merged` draws the routed reviewers named in `job.reviews`, or every
routed reviewer when that names none, as `round_reviewers` does. Before `review` it draws every
routed reviewer. An earlier round draws only the reviewers with a review file in its folder. A
round settles when every chip it draws has a verdict. `tests/test_dashboard_browser.py` gained two
tests: a job whose round 2 picked only `spec` shows one reviewer chip in round 2, which turns `PASS`
once its review is written and keeps that one chip after the job moves to round 3, and a job in
round 1 at `review` with one review missing shows that chip as waiting. The first test failed
against the old page, which drew every routed reviewer in round 2. `CHANGELOG.md` has a Fixed entry.

## 2026-12-19: step 17a added

Job 111 (step 17, #352) reached `needs-human` because the UI reviewer wrote PASS with "not looked at
in a browser: I judged it on the diff plus the browser tests" and gave no environmental reason. The
UX reviewer wrote PASS and said it did not open the page "since the browser tests already exercise
it", with no `not looked at in a browser:` line at all. Both had read `factory/project.md`, whose
Dashboard fixtures section says how to serve the board, so a missing fallback was not the cause: the
"Look at it" rule was easy to talk around.

Step 17a changes the "Look at it" section of both reviewer agent files. A passing browser test never
replaces opening the page, the `not looked at in a browser:` exception needs an environmental cause
(no `agent-browser`, the server fails to start from a clean checkout, no data), and where AGENTS.md
names no dev server the agent follows the project's own serve steps without the agent files naming
a section of `factory/project.md`. Any other cause for not looking means retry or `VERDICT: CHANGES`. A test in `tests/test_agent_reviewers.py` checks the wording in both files, including the same serve-steps sentence, and that neither names "Dashboard fixtures".
Left out on purpose: making `job` refuse a review that skipped the page, which needs new parsing in
`factory/lib`; it becomes its own step if the prompt change doesn't hold. `.claude/*` is an escalate
path, so the PR will escalate to the owner for review.
## 2026-12-19: step 16 built (#353)

`not_from_base` in `factory/lib/paths.py` gained a keyword-only `branch_side` flag. Without it the
helper behaves as before. With it, a file the branch side of a merge changed since that merge's
merge base (`changed_paths(sha...m[1])`) is never left out on account of that merge.
`pick_reviewers` in `factory/lib/reviews.py` passes the flag, so a round whose base merge keeps the
base's version of a code file the branch changed in an earlier round gets every routed reviewer.
A resolver round passes no flag and keeps the older rule, because
`test_a_resolver_round_that_took_the_base_names_spec` pins spec alone for a resolver that took the
base, and the resolver path was out of scope. `round_prose_files` in `factory/lib/owners.py` keeps
the old rule, so the builder's prose-edit check is unchanged. `tests/test_stage_review_reviewers.py`
gained a test of the dropped branch change (it failed against the old code) and a variant where the
branch changed another code file and the merge brought in a file only the base changed, which stays
prose-only. `tests/test_stage_build.py` gained a test where the builder's merge keeps the base's
version of `README.md` and `advance` still leaves `build`. `base_commit` moved from the reviewer
tests to `NextEnv` in `tests/stage_env.py` so both files share it. SKILL.md's pick rule names the
merge base, and `CHANGELOG.md` has a Fixed entry.

## 2026-12-19: step 13 built (#356)

`save` in `factory/lib/store.py` now writes `job.tmp` first, then appends the moves to `events.jsonl`,
then replaces `job.json` with the temp file and makes the queued renames. A failed temp write refuses
through `Refused` with `job.json` unchanged and no event appended, and removes `job.tmp` when it is a
regular file. A directory someone else put there stays. A failed append removes `job.tmp` and refuses
with the existing "could not log the move" message. A refused save makes no renames, and the moves
leave the queue only after the append succeeds. The docstring states the order and what each failure
leaves. `tests/test_cmd_advance.py` gained a test with a directory at `job.tmp`: `job advance` exits
non-zero with no traceback, `events.jsonl` and `job.json` are unchanged and the directory is still
there. It failed against the old code with a raw `IsADirectoryError`. The existing "cannot be logged"
test now also checks that no `job.tmp` is left. `CHANGELOG.md` has a Fixed entry.

## 2026-12-19: step 12 built (#357)

`factory/bin/gate` now dies (exit 2, a `gate: PR body ...` line) when the leak check can't read the
PR body, before `checks.sh` runs, so no `checks.md` is written and it is no longer a leak finding.
The reuse note and the `GATE:` line name only the commit, never the recorded event's `source`.
`job next` routes a small-conflict merge with no `merge` key to `job resolve-check` whether or not
the gate wrote a verdict, so a merge gated but not pushed is pushed by the existing resume path.
`sync_with_base` runs a gate that exits 2 once more, and after a second exit 2 resets to the
pre-merge head and refuses with the gate's message, leaving the stage alone. SKILL.md states the
retry rule and the new recovery. The fake `gh` gained a `fail_once` fixture. New tests:
`test_unreadable_pr_body_gives_no_verdict` (replacing the FAIL test),
`test_reused_pass_prints_nothing_from_the_event`, `test_resolve_check_pushes_a_merge_gated_but_not_pushed`,
`test_gate_with_no_verdict_runs_once_more_then_stops`, and the two `test_gate_with_no_verdict_*`
sync-base tests. `test_reused_checks_md_names_the_sha` and
`test_gate_with_an_unpushed_small_conflict_merge` take the new wording and route. Each failed
against the old code. `CHANGELOG.md` has Fixed and Changed entries. The GLOSSARY Gate entry went to
the prose-writer.

## 2026-12-19: step 14 built (#358)

`job feedback` (`cmd_feedback` in `factory/lib/commands.py`) now reads the feedback's numbered items with
`numbered_items`, the loop `check_spec_criteria` used, now shared in `factory/lib/owners.py`. `feedback_items` there
checks the tags before anything is written: once one item is tagged, each must be exactly `[build]` or `[prose]`, and
a `[prose]` item must name an `owners.prose` file as a whole path, so `templates/README.md` doesn't name `README.md`.
Each `[prose]` item adds one `brief_add` entry per prose file it names, with the new round and the item as one line.
All-`[prose]` feedback on a job with a PR and a READY `build.md` advances to `prose`; anything else goes to `build`, as
before, and a mixed round reaches the prose-writer through `prose_work`'s unbriefed entries. `TRANSITIONS` in
`factory/lib/store.py` gained `needs-human → prose`. The feedback branch of `move` in `factory/lib/stages/waiting.py`
now takes prose too: it calls `start_prose` and `write_brief_add` after the round starts, and an approved job takes
it unless `resolve-check` accepted a merge at HEAD. `exempt()` in `factory/lib/stages/machine.py` doesn't list
these moves, and `route_target` refuses `job advance <id> prose` from a waiting job with a message naming
`job feedback`.

`next_round` in `factory/lib/stages/shared.py` records the ending round's picked reviewers as `last_picked`, because
`job.reviews` is reset there and nothing else kept which reviewers a round picked. `pick_reviewers` in
`factory/lib/reviews.py` adds, in a prose-only round, each reviewer in `last_picked` whose review is missing or
malformed. A job with no `last_picked` counts every routed reviewer as picked, which can over-review an old job but
never skips one. The builder prompt handles only the `[build]` items of tagged feedback, and SKILL.md's feedback
bullet gives the format and the no-added-tags rule. `tests/test_cmd_feedback.py` gained tests of both moves to
prose, mixed, untagged and blocked-build feedback, and the four refusals; `tests/test_stage_review_reviewers.py` the
two picks after a prose feedback round; `tests/test_stage_waiting.py` the refused `advance <id> prose`.
`.claude/agents/prose-writer.md` still says `brief-add.md` holds the builder's facts; rewording it is left as a
follow-up.
Round 2: the adversarial review showed that all-`[prose]` feedback on an approved job whose resolver merge
`resolve-check` had accepted but not yet moved took the resolver's path and left the items unbriefed. `job feedback`
now refuses that feedback before writing anything and says to run `job advance <id>` first.

## 2026-12-19: step 19 built (#359)

The owner asked for the factory skill to be read against this epic's changes, the DEVLOG and ADR 9, and trimmed
without changing the workflow. The step was written into the plan after the work, at the owner's word, so it has no
issue and no factory job: it was done in a session with the owner and reviewed in PR #359.

The review found the skill matched the routes as built, with eleven places where its wording had drifted from the
code and twelve where it held text the orchestrator never acts on. The fixes of the first kind: the `wait` row
waits on the owner, an approved job holds "its slot", the `approved` refusal names `protected_paths` as
`factory/lib/stages/approve.py` does, `job reject` moves a job to `rejected`, the last guardrail and the description
name add-step, and the pipeline lists pr-body before pr-tour. Retries said "resume once" while the approve section
said to respawn the approver for its rewrite prompt; the owner kept the respawn, and Retries now names it and the
reviewers as its two exceptions. Step 1 of the loop says which returns don't start it: a reviewer's while others
of its round still run, and a pr-tour or pr-body agent's. The `run: none` note no longer lists "a job without
owners", so step 1's done-when (d) grep prints nothing again.

What went, because a script holds it and prints the result: the reviewer pick rule in the pipeline, the preflight
check list, the refusal causes in Retries, what makes a conflict small, and when `advance <id> build` is refused.
The approve steps were written three times and are one list now, in the same order: PR body, merge, tour. The owner
asked whether the tour should come before the merge and kept it after, since a tour of a PR the factory merged has
no reader. The "fix passes ran out" case after `resolve-check` went too: a resolver round starts with no `fix`, so
its first gate failure always goes to `build` or `prose`.

The steps for a PR that conflicts with its base, about a fifth of the file, moved to
`.claude/skills/factory/references/conflicts.md`. SKILL.md keeps `job sync-base`, "don't resume the builder" and
the cases that call for reading the file. `manifest.json` lists it, and `tests/test_config_literals.py` scans
`references/*.md` so the moved text stays under the copied-value check. `gh issue comment` and `gh issue create`
take the owner's words on stdin, as `job feedback` and `job reject` do.

Steps 12, 13 and 14 merged while the PR was open and changed SKILL.md. The merge kept the trimmed text and took
their rules: the gate's exit 2 retry in step 3 of the loop, tagged feedback in the feedback bullet, and step 12's
`sync-base` and `resolve-check` wording in the reference file. `tests/test_agent_conflict_resolver.py` reads the
conflict steps from the reference file and gained a test of SKILL.md's pointer; the three `test_skill_factory*.py`
files follow the one approve list. No file under `factory/` changed. Not done: a factory run on the new skill, so
the first run with a conflict is the test of whether the orchestrator opens the reference file.

Review of #359, same day. A code review and an adversarial pass, both on sonnet, found no regression. Their
findings, all fixed: a line of the owner's text that is exactly `EOF` would end the heredoc early and run the rest
as shell, so the four heredocs use a longer delimiter and the skill says to pick another when the text has that
line; the `run: none` note lost its example for a job with no `owners`, which the code still prints, so it is back
in words step 1's grep doesn't match; and no test pinned the two Retries exceptions or the approver's respawn, so
`tests/test_skill_factory.py` now does. Both passes confirmed the "fix passes ran out" case is unreachable.

The owner then reported that the orchestrator kept calling `TaskStop` at the end of each job and the call found no
agent. The stopping section told it to stop every agent of a finished job, the pr-tour and pr-body agents after
they returned, and the resolver after `resolve-check`, all of which had already returned, and `TaskStop` only
stops a running task. The section now says a returned agent is never stopped, keeps `TaskStop` for an agent still
running when the owner merged the PR or stopped the job, and says a failed call is not retried. What the old rule
also did, keeping a finished job's agents from being resumed, is stated on its own: a job that comes back gets a
fresh agent. All twelve agent files end with a one-line reply, and every one with Bash has the rule against
handing back while a command runs; the pr-tour and pr-body prompts, which run on `general-purpose`, gained that
line. This part is a change in what the orchestrator does, where the rest of the step is not.

A second code review and adversarial pass on the stopping rule, again on sonnet. The adversarial pass ran each
rule as a mutant and said to fix the tests first: the rule against resuming a finished job's agents, the builder
resume rule and the new prompt line could each be deleted with the suite green, and nothing kept an old
"stop its agents" sentence from coming back outside the section. `tests/test_skill_factory.py` and
`tests/test_agent_conflict_resolver.py` now pin those, and one test fails when `TaskStop` is named anywhere but the
stopping section. Both passes saw the section give two answers for a pr-tour or pr-body agent still running when the
owner merges or stops the job; it now says to stop it with the others. It also says a returned agent can still be
resumed while its job is moving, and that another heredoc delimiter is quoted the same way. Left as it was: the
heredoc's closing line is indented inside the skill's bullets, as before this step, so the orchestrator has to
write it at the start of the line.

## 2026-12-19: step 17a built (#361)

The "Look at it" section of `.claude/agents/reviewer-ui.md` and `.claude/agents/reviewer-ux.md` now says a passing
browser test never replaces opening the page with `agent-browser`, and that "the tests already drive the page" is
not a reason to skip it. The `not looked at in a browser: <why>` exception names exactly three environmental
causes: no `agent-browser`, the server fails to start from a clean checkout, no data to show. "A missing env file"
is gone from the list, and any other cause, such as a port clash or a timeout, means retry or `VERDICT: CHANGES`,
never PASS. The branch-cause bullet is unchanged. One sentence, the same in both files, sends the agent to the
project's own serve steps in `factory/project.md` when AGENTS.md names no dev server, without naming a section of
that file. Nothing outside the section changed.

`ReviewerLookTest` in `tests/test_agent_reviewers.py` pins the new wording in both files, checks that the
serve-steps sentence is identical and that neither file names "Dashboard fixtures". It fails against the files on
`main`. `CHANGELOG.md` has a Fixed line for the step.

## 2026-12-19: step 18 smoke runs

The three smoke runs ran one after the other and met the step's checks. Every `advance` event out of `build`,
`prose`, `gate`, `review`, `needs-human` or `approved` matches a row of ADR 9's route table or an exempt move.
`checks.sh` ran four times, each on a new sha under the same key, so no passed run was repeated. Run (c)'s
`events.jsonl` has `approved → prose` in round 2 and no move into `build` after it, and its round 2 review ran
`spec` alone.

| | Run (a) build only | Run (b) prose, clean | Run (c) prose feedback |
|---|---|---|---|
| Job | 116-smoke-run-a-build | 117-smoke-run-b-prose | 118-smoke-run-c-prose |
| Issue / PR | #362 / #364 | #365 / #366 | #367 / #368 |
| Rounds | 1 | 1 | 2 (round 2 from the owner's `[prose]` feedback) |
| Fix passes | 0 | 0 | 0 |
| `checks.sh` runs | 1 (120 s) | 1 (154 s) | 2 (141 s, 139 s) |
| Agents spawned | 8: intake, spec-writer, builder, three reviewers, approver, pr-body; no prose-writer | 9: as (a) plus the prose-writer | 13 plus 2 resumes: round 1 as (b); round 2 a prose-writer, `reviewer-spec`, approver and pr-body |
| Cost | $1.30 | $1.42 | $1.99 |
| Wall time | 7m50s | 8m20s | 27m04s to the second approval |
| End | merged by the factory | merged by the factory | approved, merged by the owner |

The agent counts come from the orchestrator session, since neither `events.jsonl` nor `job.json` records spawns.
Costs cover the factory's agents only. About 8 minutes of run (c) was the session stalling during a `/plugin`
command, and 7m17s was the wait for the owner's feedback. The two resumes in run (c) were reviewers that replied
with a verdict and no file (round 1 adversarial, round 2 spec); each wrote it after one resume. Auto-merge was on
for runs (a) and (b) and turned off before run (c), as the plan asks.

## 2026-12-19: steps 20 to 25 added

An audit of the smoke runs found three things to fix, and the owner added three more while the follow-ups were
planned. Step 19 was already taken, so the new rows are 20 to 25. Step 18's record went in the entry above
instead of a row of its own: the agent counts aren't in any job file, and step 18 was already the owner's.

- **20**: `job queue` printed `hold` with "concurrency 5 reached" for the smoke issues while no job ran, because
  older open issues take the free slots first. Which rows get `new` stays the same. The note always says how
  many slots are in use (an approved job waiting for a merge holds one) and how many rows it is behind, leaving out a part that is zero. It doesn't say "older",
  since a replied `needs-info` issue takes a slot before new issues whatever its number.
- **21**: two reviewers replied with their verdict and no file, one asking the orchestrator to save it. The rule
  to write first sat only near the top of each brief, and the closing line asks for a one-line reply. Every
  reviewer file now repeats the rule at the end, and the test globs the files so a later reviewer is covered.
- **22**: the adversarial reviewers ran two or three commands each, made no scratch worktree and wrote no
  breaking test. Their review must now show where it ran: a `Ran:` line per breaking test or a `No test:` line
  per untested file, and `job next` treats a review with neither as malformed. That can't force effort, but a
  skipped hunt shows as `No test:` lines the owner can read. A stronger model for the lens is the next option;
  it needs a `factory/config.json` edit.
- **23**: the approver writes `decision-<round>.md` and never `decision.md`, so the newest decision is not the
  one file without a number. The approve stage tells rounds apart by name instead of by mtime, which is safe
  because every way back into the approve stage starts a new round; a test pins that. A forced escalation still
  overwrites the round's file, as it overwrites `decision.md` today. The code review found readers the first
  draft missed (`machine.py`'s issue comment, the feedback cutoff in `waiting.py`, the resolve-check rename), so
  the row names them and its grep matches every quoting.
- **24**: `job pr-body` left `pr-body.md` and an identical `pr-body.final.md`. It now checks and posts a
  temporary copy outside the job folder, which keeps the "the checked text is the posted text" guarantee.
  The copy's directory is removed even when a check refuses, so a flagged body isn't left in the temp folder.
- **25**: the drawer links to the PR tour, so the owner can open it on a phone through the dashboard. Showing
  the tour inside the drawer was the first draft; a link is less code and gives the tour the whole screen. The
  dashboard server sends `Content-Security-Policy: sandbox allow-scripts` for tour pages, since their content
  comes from the PR's diff and would otherwise run on the dashboard's origin. The header is decided on the path
  the server resolves, so a query string or an encoded URL can't skip it.

21, 22 and 23 touch `.claude/*` and escalate; the owner merges them.

## 2026-12-19: step 20 built (#376)

The `hold` note from `job queue` now says why a row waits: `concurrency <n> reached: <r> in use, behind <k>
issues`. `<r>` is the count of jobs holding a slot, the same count the slot arithmetic uses, so an approved job
waiting for the owner's merge is in it. `<k>` is the number of replied `needs-info` and new issues this listing gave
a free slot to before the row. A part that is zero is left out with its comma, and with both zero the note is the
old `concurrency <n> reached`. The word is `issue` when one issue is ahead.

Only the note changed. Which rows come out `new`, `resume`, `hold`, `wait` or `skip`, and their order, are the same,
and `tests/test_config_concurrency.py` passes unedited. Four tests in `tests/test_cmd_queue.py` pin the note: nothing
running with two issues at concurrency 1, a running job, an approved job, and a running job with two issues at
concurrency 2. All four fail against the old code.

## 2026-12-19: step 24 built (#377)

`cmd_pr_body` in `factory/lib/commands.py` no longer writes `pr-body.final.md` into the job folder. After the
pre-checks and the `Closes` append, it opens a `tempfile.TemporaryDirectory()`, writes the body there as
`pr-body.md`, and runs the leak check, gitleaks, the private-values check and `gh pr edit --body-file` on that one
file, in the same order and with the same arguments as before. The `with` block removes the directory whether the
post succeeds, a check refuses or `gh` fails, so a flagged body isn't left behind. The refusals, their messages and
the posted text are unchanged.

The tests in `tests/test_cmd_pr_body.py` could no longer open the `--body-file` path after the command ended, since
the file is gone by then. Each test now swaps its own `fakebin/gh` link for a small wrapper that copies that file
aside while `gh pr edit` runs and then calls the shared fake `gh`, and `posted()` reads the copy. `setUp` sets
`TMPDIR` to an empty folder the test owns. Two new tests cover the step's Done when: after a post the job folder's
only Markdown file is `pr-body.md` and `gh` got its exact bytes, and after a refused post with a brain leak nothing
was posted and the test's `TMPDIR` is empty. `CHANGELOG.md` has a Changed line. `factory/lib/*` escalates, so the
owner merges this.

## 2026-12-19: step 25 built (#378)

- **Drawer**: `refreshDrawer()` asks for `jobs/<id>/pr-tour/tour-<pr>.html` with a `HEAD` request when the job
  has a PR. When the file is there, `#d-links` gets a `PR tour` link built with the existing `link()` helper, so
  it opens in a new tab with `rel="noopener"` and a relative `href`. The result is kept per job, so the second
  write (when the merge chip arrives) and every poll redraw keep the link. A missing tour is a quiet 404, with no
  note in the drawer and no error on the status bar.
- **Server**: `Handler.end_headers` adds `Content-Security-Policy: sandbox allow-scripts` when the request's
  path, resolved by `translate_path`, is `jobs/<id>/pr-tour/<name>.html` under the served folder. That path has
  the query dropped and is percent-decoded, and the match ignores letter case, since a case-insensitive
  filesystem serves `PR-TOUR/TOUR-7.HTML` as the same HTML page. The header goes on error answers for such a
  path too. No other response gets it.
- **Tests**: `tests/test_dashboard_server.py` checks the header on the plain path, with `?v=1`, percent-encoded
  and upper-case, and its absence on `dashboard.html`, the `pr-tour/` listing and `/pr-state/7`.
  `tests/test_dashboard_browser.py` checks that the drawer of a job with `pr` 7 and `pr-tour/tour-7.html` links
  exactly `jobs/<id>/pr-tour/tour-7.html`, and that a job with a PR but no tour has no link and no error.
- `README.md` is unchanged: it names only the drawer's merge chip, not its links, so the plan's condition for
  it doesn't hold.
- Round 2: the adversarial review found that the first `#d-links` write waited on the tour's `HEAD`, so a
  switched drawer briefly showed the previous job's links. The drawer now writes its links at once, and the
  `HEAD` runs alongside and redraws them when it answers. A source test fails on an `await findTour`.

## 2026-12-19: step 21 built (#379)

The closing paragraph of each of the six reviewer prompts in `.claude/agents/reviewer-*.md` now reads: call Write
for `review-<r>.md` first, then reply with one line, its first line. The reply is not the review, and the
orchestrator never saves a reply as the review. The old closing line only asked for the reply, so a reviewer could
give its verdict there and write no file. The rule near the top of each prompt is unchanged, and nothing else in
those files changed.

A new test, `ReviewerClosingTest` in `tests/test_agent_reviewers.py`, globs `.claude/agents/reviewer-*.md`, so a
reviewer added later is covered without a list to update. For each file it takes the last paragraph and checks that
it names that file's own `review-<r>.md`, that "call Write" comes before "reply with one line", and that it says the
reply is not the review and the orchestrator never saves a reply as the review. A copy of the spec reviewer under a
new name, and a reviewer put back on the old wording, both fail it. `test_reply_rule_comes_last` now pins the new
last line of the adversarial reviewer.

`.claude/*` is an `escalate_paths` entry, so the job escalates and the owner merges it.

## 2026-12-19: step 22 built (#380)

`.claude/agents/reviewer-adversarial.md` adds a `## Where I ran` section to the end of its review layout: the
scratch worktree path, then `Ran: <command> → <result>` or `No test: <file> → <why no test was practical>` lines.
A new rule says the section is required in every review, PASS or CHANGES, that each line starts with exactly
`Ran:` or `No test:` with no bullet, and that `job` counts a review without one as malformed. `review_problem` in
`factory/lib/reviews.py` checks this for the adversarial reviewer only, after the verdict line and before the
PASS return: no section gives ``no `## Where I ran` section``, and a section with neither line form gives ``no
`Ran:` or `No test:` line under `## Where I ran` ``. Lines in a code fence don't count. `tests/stage_env.py` gains
`WHERE_I_RAN` and `ADVERSARIAL_PASS`, and the well-formed adversarial fixtures in `tests/stage_env.py`,
`tests/test_stage_review.py`, `tests/test_stage_review_reviewers.py`, `tests/test_stage_review_reports.py`,
`tests/test_cmd_advance.py` and `tests/test_stage_gate_fix_pass.py` use them. New tests check the brief's section
and five stage cases: PASS and CHANGES without the section, a section with neither line form, and a section with
a `Ran:` line or only `No test:` lines, which routes to approve. `.claude/*` and `factory/lib/*` escalate, so the
owner merges this.

## 2026-12-19: step 23 built (#381)

The approver now writes `decision-<round>.md` for the round the job reached it in, and nothing in `factory/lib`
names `decision.md`. `route` in `factory/lib/stages/approve.py` reads only the current round's file, so the mtime
check against the round's reviews is gone, and the rewrite prompt and the refusal in `move` name the round's file.
`escalate` in `factory/lib/stages/shared.py` writes the round's file, and the needs-human and approved comment in
`factory/lib/stages/machine.py` posts it. The two renames in `factory/lib/stages/waiting.py` are gone, and the
feedback cutoff for an approved job reads the mtime of the round's file before the round is raised. With no caller
left, `rename_after_save` and its `_renames` queue are removed from `factory/lib/store.py`. The dashboard ranks every
`decision-<r>.md` in the decision slot by round number and still lists an older job's `decision.md` after them.
Fixtures 008 and 009 hold `decision-1.md`, and 010 keeps `decision.md` as an older job's leftover.

`FreshDecisionTest` in `tests/test_stage_approve.py` gives way to `RoundDecisionTest`. It drives a job through two
rounds and checks that `decision-1.md` doesn't satisfy round 2, that the folder ends with `decision-1.md` and
`decision-2.md` only, that the needs-human and approved comments carry round 2's file, and that the rewrite prompt
names it. The feedback and resolve-check tests assert that the round's file stays where it is as the round goes
up, and the forced-escalation tests read the round's file. `tests/test_dashboard.py` checks the new rank in
`fileRank`. `.claude/*` and `factory/lib/*` escalate, so the owner merges this.

Round 2, after the owner's feedback: `job feedback` on a job whose round has no `decision-<round>.md` now refuses
with a message naming the missing file, where it raised `FileNotFoundError` before. `tests/test_cmd_feedback.py`
covers it with an approved job that holds only `decision.md`.
Round 3, after the adversarial review: a refused `job feedback` no longer leaves its `feedback-<k>.md` behind.
`cmd_feedback` in `factory/lib/commands.py` removes the file when the move or its save fails, so the refusal above,
a failed `gh` call and a refused save all leave the job folder as they found it.
