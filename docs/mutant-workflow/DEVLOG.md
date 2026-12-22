# Mutant workflow: devlog

## 2026-12-18: Mutant workflow planned (steps 1 to 8)

The owner asked for a new review lens, `reviewer-mutant`, that tests the tests. It combines two
references: the `mutation-testing` skill of dmoka/skills, and the `pr-test-analyzer` agent of
Anthropic's pr-review-toolkit.

Reading the two against the factory found three things that shaped the grill:

- **The skill's tool doesn't fit this repo.** Its Python tool needs `pytest`. The tests here are
  `unittest` classes that run real commands in a temporary repo.
- **A reviewer can't run the skill's loop.** The skill writes the killing tests and spawns a fresh
  judge per equivalent claim. A factory lens never edits code and has no Agent tool.
- **Reviewers are routed at intake,** from risk and surfaces, before a diff exists. "Whenever there
  is a test" needed its own rule.

The grill settled these:

- **Mutants are planted by hand** in a scratch worktree, with a tool as a per-project option. ADR 13
  records it and what it costs: a PASS covers only the mutants tried.
- **The static pass of pr-test-analyzer runs first** and chooses where the mutants go. Its 1 to 10
  rating decides which unproved gaps block (8 and above). Its praise section is dropped.
- **The reviewer reports and the builder kills.** The builder's equivalent claim is judged by the
  reviewer in the next round, which keeps the skill's rule that the agent that wants a green gate
  never decides what is equivalent.
- **When it runs.** The first proposal was every job that changes code or tests. The owner chose
  instead: a job whose spec lists a test file. The grill added the branch diff as a second way to
  have tests, for a builder that adds a test the spec didn't list.
- **Later rounds.** The owner first proposed "only when tests changed". That left code-only fix
  rounds unmutated, and the owner turned the gap down. The rule became ADR 9's, unchanged.
- **Routed by risk.** The first proposal was a block of its own. The owner wanted it under
  `routing` like the other reviewers, so a low-risk job can skip mutation.
- **`test_paths` stays short** because the factory's matcher lets `*` cross `/`: one pattern covers
  a naming convention at any depth. The owner asked whether the list could grow too large in a
  project with many folders.
- **The dashboard cards get wider** in step 6, at the owner's request, so a round with every
  reviewer on fits its chips on one line.

`GLOSSARY.md` gains Mutant, Survivor, Equivalent claim and Test paths in the plan's PR.

The code review of the plan found four problems, all fixed before the PR:

- **The config keys can't come from a job.** A test holds the top-level keys of
  `factory/config.json` and `templates/config.json` equal, and the first is protected. Step 3 is
  now the owner's: both files and the README table in one PR. Preflight and the guide moved to
  step 4.
- **A round with only equivalent claims could not leave build,** because the route waits for a
  commit. Step 5 makes a READY `build.md` of the round with a claim count as the builder's run.
- **A risk that routes `mutant` alone would stall** a job without tests, since an empty pick falls
  back to every routed reviewer. Preflight refuses that config.
- **After a base merge the reviewer would mutate code the job never wrote.** Step 1 limits later
  mutants to the branch's own diff, and to the conflicted files in a resolver round.

## 2026-12-20: step 1, the mutant reviewer (#392)

Added `.claude/agents/reviewer-mutant.md`, modelled on the adversarial reviewer. It runs a static pass
that rates test gaps 1 to 10, plants at most `mutant.max_mutants` mutants by hand in a scratch worktree
`.worktrees/<job-id>-mutant`, and writes `round-<N>/review-mutant.md` with `## Summary`, `## Findings`,
`## Mutants`, `## Judged claims` and `## Notes`. Also added: a `MutantAgentTest` class and three
`RepoTest` checks in `tests/test_agent_reviewers.py`, `reviewer-mutant` in `OTHERS` of
`tests/test_agent_brain.py`, the manifest line, two `NOTICE` credits (the mutation-testing skill, MIT,
with its full text, and the pr-test-analyzer agent of pr-review-toolkit, Apache-2.0, with the standard
notice and URL), and a CHANGELOG line.

The lens is not routed yet: no risk under `routing` names `mutant`, and the config keys come in step 3.

Decisions made while building:

- **The reviewer names the commit it reviewed** in the first Summary bullet. A later run needs it to
  find the lines that changed since its last review, so it diffs that commit against the branch and
  keeps only lines that are also in `git diff <base>...<branch>`.
- **A resolver round is found from `resolver-<k>.md`:** one newer than the last review, starting
  `RESOLVED <sha>`, lists the conflicted files the reviewer limits itself to.
- **`[prose]` is never used by this lens,** since it never mutates prose. Every finding is `[build]`.
- **Round 2:** the adversarial review showed the cap test let "never more than eight" through. It now
  rejects a number after "at most", "more than", "up to", "maximum of", "cap of" or "limit of", in
  digits or words.
- **Round 3, the owner's feedback:** every `review-mutant.md`, PASS or CHANGES, now ends with a
  `## Where I ran` section like the adversarial review's: the scratch worktree path, a `Ran:` line for
  the clean run and each mutant, and a `No mutant:` line for each changed file it planted nothing in.
  Files with nothing planted moved there from Notes. `review_problem` in `factory/lib/reviews.py` now
  counts a mutant review with no section, or with neither line form, as malformed, and the step 1 row
  in the plan says so.

## 2026-12-20: step 6, dashboard and the orchestrator's text (#394)

The dashboard labels the mutant reviewer's chip `mut` (`SHORT`) and ranks `review-mutant.md` right
after `review-adversarial.md` in the drawer (`ROUND_ORDER`). The `.board` column minimum and `.col`'s
`min-width` went from 335px to 360px, and the phone rule is unchanged. The `007-approve` fixture now
routes all seven reviewers and has a PASS review from each in round 1, so the board gets no new card.
The factory skill's reviewer line names `mutant`: it runs when routed and only in a job with tests.
Text tests in `tests/test_dashboard.py` pin the label, the order and the 360px width, and a new
browser test checks the fixture's round row at a 1280x800 viewport.

Decisions made while building:

- **335px already fit, with about 0.02px to spare,** on the spec's measurement (macOS, 1280px
  viewport). A test that only checks the chips share one vertical offset would pass with the width
  reverted, so the plan's second Done when could not hold.
- **So the browser test also asks for 16px of spare width** in the row, measured from a hidden
  max-content clone of the row in the same card. That is about 5% of the row, room for a slightly
  wider monospace font.
- **360px** is the smallest round value that clears that margin. With 335px put back, the test fails:
  the row needs 304.5px of its 309px.

## 2026-12-20: step 5, the builder answers a survivor (#393)

`.claude/agents/builder.md` has a new "Answer a mutant review" section. A `[SURVIVED]` finding gets a
killing test that asserts the business outcome through the public entry point. A mutant no input can
tell from the code gets an entry under `## Equivalent claims` in `build.md`, with the finding's number
and round, why, and whether it holds in isolation or only for the current callers. A `[REASONED]`
finding gets the test it asks for. The `build.md` template shows the optional section before the Log.

`builder_ran` in `factory/lib/stages/build.py` now also counts a READY `build.md` written this round
with a non-empty `## Equivalent claims` section, so a round answered only with claims goes to the gate.
`route` passes it the `earlier` list it already builds, so both use one "written this round" test.

Tests: a new `tests/test_agent_builder.py` reads the three rules, the template and the shared heading.
Three new route tests in `tests/test_stage_build.py` cover a claim this round (gate), an empty claims
section (builder) and a claim left from round 1 (builder). Reverting the route change fails the first,
and dropping the "written this round" test fails the third.
- **Round 2:** the adversarial review showed that the template's placeholder line under
  `## Equivalent claims` counted as a claim, so a copied template sent a round with no commit to the
  gate. The heading left the template, and a rule under it says to add the section between Validation
  and Log only with a claim. The prompt also says a claim answers only its own finding.
- **Round 3:** the adversarial review showed that "None." under the heading also counts as a claim. The
  rule under the template now says never to write "None" there. The route still counts any non-empty
  section, as the step asks. Whether a claim should count only when `review-mutant.md` is the round's
  only CHANGES review is left to the owner.

## 2026-12-20: step 2, the lens runs only in a job with tests (#395)

Added `has_tests` to `factory/lib/reviews.py`: a job has tests when a path in `owners.build` or
`owners.prose`, or a path the branch changed against the base (`origin/<base>...HEAD`), matches
`test_paths` through `matching`. A missing or empty `test_paths` means no job has tests, and the result is
worked out on every call, never stored in `job.json`. `pick_reviewers` now leaves a routed `mutant` out of a
job without tests in every round and every fallback, and for a job with tests adds it whenever no earlier
round has a `review-mutant.md`, even in a prose-only round. After that `mutant` follows the rule the other
reviewers follow. A job that doesn't route `mutant` picks as before and never runs the has-tests check. Ten
new tests in `MutantPickTest` in `tests/test_stage_review_reviewers.py` cover the step's Done when, and a
CHANGELOG line describes the rule.

Decisions made while building:

- **The old picking rule moved, unchanged, into `routed_pick`.** `pick_reviewers` calls it and then applies
  the `mutant` rule, so the ADR 9 rule and the mutant rule each sit in one place.
- **The `mutant` filter runs after the `picked or routed` fallback,** so a job that routes `mutant` alone
  with no tests gets an empty pick and `round_reviewers` falls back to every routed reviewer. Step 4's
  preflight refuses that config.
- **A prose-only round with tests and no earlier `review-mutant.md` names `mutant`,** for example when
  `test_paths` was set after round 1. A test covers it.

## 2026-12-20: step 5a added, tighten a round with only claims

Step 5 (#393) was merged as it is, with two findings its adversarial reviews raised in rounds 1 to 3
left to the owner. Any text under `## Equivalent claims`, even "None.", counts as a claim. And one claim
lets a round with no commit leave build while another review's findings still need code. Step 5a
closes both in the route, so the prompt is no longer the only guard. Decisions from the add-step round:

- **Only numbered entries count.** `builder.md` already asks for one numbered entry per finding, so the
  route checks that shape. "None.", prose or an empty section count as no claim.
- **A claim counts only when the mutant review was the only one asking for changes.** With any other
  review at CHANGES in the last round, the round still needs a commit.
- **Never in a round started by `job feedback`.** A claim answers a mutant finding, not the owner's
  feedback. Feedback that asks for a test change gets a commit, which counts as before. Feedback that
  asks for a claim is not handled for now: it has not happened, and a feedback keyword for it would be
  a step of its own.
- **Claims are not matched to finding numbers.** The mutant reviewer judges each claim in its next run,
  so the route checks only shape and which reviews asked for changes.
- It needs only step 5. It reads review files by name, so it works before `mutant` is routed.
- **Review fixes:** the step 5 route tests run in round 1 with no mutant review, so their fixtures
  may gain an earlier round where only the mutant review says CHANGES. The test for a claim left from
  an earlier round must keep only the mutant review at CHANGES, or it would pass without the "written
  this round" check. A feedback round is told as `build_prompt` tells it, by the newest feedback file
  being newer than the last round, so one old feedback file doesn't turn claims off for good.

## 2026-12-20: step 5a, tighten a round with only claims (#398)

`builder_ran` in `factory/lib/stages/build.py` now counts a claim only when it is a numbered entry under
`## Equivalent claims`, the last round's `review-mutant.md` is its only review at CHANGES with every other
review at PASS, and owner feedback didn't start the round. A commit still counts in every case. The
feedback test moved out of `build_prompt` into `feedback_round` in `factory/lib/stages/shared.py`, which
both call, so a feedback round is told one way. `builder.md` says only numbered entries count, and when
a claim leaves build without a commit.

Tests: five new route tests in `tests/test_stage_build.py`, each with no commit in the round. "None."
under the heading names the builder. A claim with only the mutant at CHANGES names the gate, and one
with the code review at CHANGES too names the builder. A claim right after `job feedback` names the
builder, and one two rounds after it names the gate. The three step 5 route tests now run in round 2
after a mutant-only CHANGES round. On the base branch's `builder_ran`, the "None.", code review and
feedback tests fail. Dropping the "written this round" test fails the earlier-round claim test.

Round 3: the adversarial review found that `builder_ran` matched verdict lines exactly, so a review the
review stage accepted with other spacing, such as `VERDICT:PASS`, blocked a valid claim. `builder_ran` now
reads verdicts with the review stage's `VERDICT:\s*(PASS|CHANGES)` match, and a route test covers it.

## 2026-12-20: step 3 done, the config keys

The owner's PR adds `test_paths` and `mutant.max_mutants` to both configs, after `prose_paths` and
`surface_reviewers`, routes `mutant` on the template's reviewer model under `medium` and `high`, and adds the
README rows. Code reviews and adversarial reviews ran over three rounds. Decisions:

- **The template's `test_paths` grew to 16 patterns.** The first six missed Maven and Gradle (`src/test/`),
  RSpec (`spec/`), pytest beside the code, Jest (`__tests__/`) and .NET (`*Tests/`), and a routed lens with no
  match is skipped without a word. The plan's "stays short" still holds per convention: one pattern covers a
  convention at any depth, and a loose pattern only costs an extra review.
- **This repo's `test_paths` is `tests/*` and `smoke/test_*`,** narrow on purpose: every tracked test module
  matches it.
- **`max_mutants` is 10** in both configs, a placeholder until step 8 measures what a mutant review costs.
- **The literal check covers the new keys.** `tests/test_config_literals.py` flags a copied cap
  (`max_mutants 10`, `10 mutants`) and a copied `test_paths` glob, so the step's allowlist entries exist: one
  per glob of the README's `test_paths` row, one for the cap row, and one for `factory/project.md`'s
  test-module naming rule.
- **A test holds `factory/config.json` unrouted.** Step 7 removes it when it routes `mutant`.

## 2026-12-20: steps 5b and 5c added, follow-ups to 5a

Added after step 5a merged (#398). An adversarial pass on 5a's `builder_ran`, run outside the factory,
and the round 2 and 3 code reviews found two things the step left open. They are split into two steps,
one concern each.

**5b, one verdict reader.** Six places in `factory/lib` read a review's verdict line. Five used
`VERDICT:\s*(PASS|CHANGES)`, and `build_prompt` matched `VERDICT: CHANGES` exactly. This drift caused
5a's round 3 bug, where a valid claim round looped back to the builder. Decisions:
- `verdict(path)` moves to `factory/lib/reports.py`, beside `first_line`. `reports.py` imports nothing
  from the factory, so every caller can use it without a cycle.
- Every reader in `factory/lib` calls it. `build_prompt` then sees a spaced CHANGES review and gives the
  builder the "Address every VERDICT: CHANGES" prompt in place of the bare one.
- `factory/dashboard.html` keeps its own JS match: it is another language and also reads `GATE:` lines.
- No existing test changes, which is what shows the rest is a pure refactor.

**5c, claims answer every survivor.** Two cases 5a's criteria never decided:
- One claim let every other mutant finding skip the builder, against `builder.md`'s "a claim answers
  only its own finding". The unanswered finding came back a round later, at the cost of a gate run
  and a review round.
- A numbered line inside a code fence under `## Equivalent claims` counted as a claim, because the
  claim regex ran before `unfenced()`.

Decisions:
- Claims count only when every round n-1 mutant finding is `[SURVIVED]` and there are at least as many
  numbered claims as findings. A `[REASONED]` finding always needs its test.
- Claims are still not matched to finding numbers, as step 5 decided. The mutant reviewer judges each
  claim in its next run, so a fixed `Round <r>, finding <n>:` form would add a format contract for little.
- `1)` and indented numbering stay unsupported. The builder is told to write numbered entries, and
  neither form has been seen.
- 5c needs 5b, because both change `builder_ran`.

Neither step is urgent: in both cases the mutant reviewer catches the gap in the next round, so nothing
bad merges. They save wasted rounds and early escalations.

## 2026-12-20: step 5b, one verdict reader (#404)

`verdict(path)` moved from `factory/lib/stages/build.py` to `factory/lib/reports.py`, beside `first_line`, and
now returns None when there is no verdict. `routed_pick`, `review_tags` and `review_problem` in
`factory/lib/reviews.py`, `sync` and `build_prompt` in `factory/lib/stages/shared.py`, and `builder_ran` in
`factory/lib/stages/build.py` read review verdicts only through it, so `reports.py` is the one file in
`factory/lib` with the `VERDICT:\s*(PASS|CHANGES)` match.

Fix: `build_prompt` compared the first line to exactly `VERDICT: CHANGES`, so a CHANGES review with other
spacing the review stage accepts, such as `VERDICT:  CHANGES`, got the bare builder prompt. It now gets
"Address every VERDICT: CHANGES".

Tests: one new route test in `tests/test_stage_build.py` gives round 1 a `VERDICT:  CHANGES` code review and
asserts the round 2 prompt. It fails on the base branch's `build_prompt`. No existing test changed, which is
what shows the rest is a pure refactor.

## 2026-12-20: step 5c, claims answer every survivor (#406)

`builder_ran` in `factory/lib/stages/build.py` keeps every step 5a condition and adds two more for a round
with no commit. Every finding of the last round's `review-mutant.md`, read with `review_findings`, must be
`[build] [SURVIVED]`, so a `[REASONED]` finding or any other tag needs a commit. There must also be at least
one numbered claim under `## Equivalent claims` and at least as many as there are findings. The claims are
counted after `unfenced()`, so a numbered line inside a code fence is not a claim. A commit still counts as
before. `builder.md` now says a round leaves build without a commit only when every mutant finding has its
own numbered claim and none is `[REASONED]`, and `tests/test_agent_builder.py` pins that sentence.

Tests: four new route tests in `tests/test_stage_build.py`, each with no commit and every other review at
PASS. Two survivors and one claim names the builder, and two survivors and two claims names the gate. One
`[REASONED]` finding with one claim names the builder, and so does a claim that sits only inside a code
fence. The two-survivors-one-claim, REASONED and fenced tests fail on the base branch's `builder_ran`. The
step 5 and 5a tests and their fixtures were left unchanged and still pass.

## 2026-12-20: step 4, preflight and the template guide (#410)

`factory/bin/preflight` gets three checks that run only when some risk under `routing` lists `mutant`.
`test_paths` must be a non-empty list of strings. `mutant.max_mutants` must be a positive whole number, typed
the way the `concurrency` check types it, so a bool, `0`, a negative or a string fails. No risk may route `mutant`
as its only reviewer: each such risk gets its own `FAIL` line naming `routing.<risk>`, and one `ok` line shows
when none does. Each failure names its key and points to `templates/config.json`. This repo's
`factory/config.json` doesn't route `mutant`, so preflight here prints none of the three. The docstring says so
in one sentence.

`templates/README.md` gets the guide to the three keys and to the optional `## Mutation` section of
`factory/project.md`, written by the prose stage. Its example patterns were chosen so that none is a
`test_paths` entry of either config, and `tests/test_config_literals.py` passes with no allowlist entry.

Tests: a new `MutantPreflightTest` in `tests/test_preflight.py` routes `mutant` under the medium risk beside the
other reviewers. It fails with `test_paths` missing and empty, with `mutant.max_mutants` missing, `0` and `"10"`,
and with a risk that routes only `mutant`. With all three right, it finds an `ok` line for each check and no
`FAIL`. With `mutant` routed nowhere and both keys removed, no line mentions them.

## 2026-12-20: step 7, route it in this repo (#412)

Done by hand, outside the factory: `factory/config.json` is protected, so no job can change it. `mutant` goes under
every risk of `routing`, on the model the other reviewers of each risk use: `sonnet` under `low`, `opus` under
`medium` and `high`. Decisions:

- **`low` routes it too, here only.** The owner's choice for this repo's factory. `templates/config.json` keeps
  `mutant` under `medium` and `high`, so a new install still skips it on small jobs.

- **The unrouted test goes.** `test_this_repo_does_not_route_mutant_yet` in `tests/test_agent_reviewers.py` is
  replaced by a test that this repo routes `mutant` under all three risks, on the same model as the other
  reviewers of each risk.
- **The test harness routes like the template.** `tests/harness.py` copied this repo's `routing`, so every
  low-risk harness job picked up `mutant` and the suite tested this repo's choice, not the shipped defaults. It now
  resets `routing` to `templates/config.json`'s, beside the other keys it resets, and a test in
  `tests/test_cmd_route.py` holds it there. An adversarial pass found it.
- **Step 3's status was still `todo`.** Its devlog entry and #399 show it merged, so the row now says done.

Checks: `factory/bin/preflight` prints `preflight: ready` with the three mutant `ok` lines, and the routing
one-liner of the Done when column prints `['low', 'medium', 'high']`.

## 2026-12-20: step 7a planned, remove a reviewer's scratch worktree

A tester found a gap that was there before this epic. The mutant reviewer works in a scratch worktree,
`.worktrees/<job-id>-mutant`, and only its own prompt removes it. `advance` in `factory/lib/stages/machine.py`
removes only the job's main worktree when the job ends. So a reviewer that crashes, times out or is stopped
leaves its scratch copy behind. Since step 7 routes `mutant` at every risk, every job now runs it, which makes a
leftover more likely. A leftover also breaks the reviewer's next run, because `git worktree add` fails on a
folder that is already there.

The adversarial reviewer has the same gap with `.worktrees/<job-id>-adversarial`. Nobody has seen a leftover:
in 133 jobs `git worktree list` shows none, so the agents have always cleaned up after themselves. The gap
was found by reading the code.

Decisions from the round:

- 7a covers both reviewers, because it is the same two lines and one fix.
- Cleanup removes exact names from one tuple of suffixes, never a `.worktrees/<job-id>-*` glob, so a worktree
  the owner made beside a job stays.
- Two places clean up: `advance` on a move to `merged` or `rejected`, even when the main worktree is already
  gone; and each reviewer's prompt, which clears a leftover before its `git worktree add`. Both delete a
  scratch folder that git no longer tracks, since `git worktree remove` refuses one and `add` still fails on
  it, and then run `git worktree prune`. A failed scratch removal never blocks the move.
- No glossary term and no ADR. Old leftovers already on disk are out of scope, since there are none.
- It changes `factory/lib/*` and `.claude/*`, so its job stops at `needs-human`. It has no order tie to the
  other steps.

## 2026-12-20: step 8 smoke run, part one, and step 8a planned

Two smoke issues, both at low risk, which routes `mutant` here on `sonnet`. Neither issue said anything about a
weak test.

**#416, a build job with tests (job 137, PR #418, merged by the factory).** The builder added
`bullets(text, heading, limit=None)` to `smoke/reports.py` and eight tests. Before the gate, the owner cut
`test_item_in_fence_left_out` down to `assertIsInstance(..., list)` and pushed that as its own commit, after
checking by hand that a mutant which drops `unfenced(...)` then passes every test.

- Round 1: `review-mutant.md` said `VERDICT: CHANGES`. It planted 10 mutants, 3 survived, and each survivor is a
  `[build] [SURVIVED]` finding. The first is the planted gap, `section_in(unfenced(text), heading)` →
  `section_in(text, heading)`. The other two are real gaps the builder's own tests had: an indented `- ` line and
  a `-` with no space. The code, spec and adversarial reviews also flagged the weakened test.
- Round 2: the builder restored the exact assertion and added two tests. `review-mutant.md` said `VERDICT: PASS`
  and listed the three replanted mutants as killed. Done when 1 and 2 hold.
- Cost and time. Each mutant review ran in about 26 seconds, at $0.084 for round 1 (10 mutants) and $0.086 for
  round 2 (5 mutants). The adversarial review cost about the same, and the code and spec reviews cost about $0.05
  to $0.06 each. The whole job came to $1.96 in 29 minutes, two gate runs of about three minutes each included.
  The numbers come from the job's subagent transcripts, priced as `factory/lib/cost.py` does. At this size a
  mutant review is cheap, so `mutant.max_mutants` stays as it is.

Two things to read again in a larger job:

- The review gives a mutant as `smoke/reports.py: <original> → <mutant>`, with no line number, though the plan
  asks for `file:line`.
- Round 2 planted two new `limit` mutants although no code line changed after round 1. The plan says later
  rounds mutate only lines changed since the last review. Here it cost nothing and found nothing.

**#417, a docs-only job (job 138, benched).** Its only file is `smoke/README.md`, a prose path, so `owners.build`
is empty. The builder checked the `[build]` criteria, committed nothing and wrote READY, which is the right
thing to do. But `check_build_ready` needs a commit on top of the base and an open PR before the prose stage,
so `job next` named the builder again and again. No prose-only job can leave build today. `job reject` refuses a
job in build, so the owner took the queue label off #417 and left the job folder as it is. Done when 3 waits.

Step 8a fixes it. Decisions from the round:

- The builder still runs on a prose-only job, because it checks the `[build]` criteria. When `owners.build` is
  empty, build leaves with a READY `build.md` written this round and no commit.
- `advance prose → gate` opens the draft PR when the job has none, after the prose-writer's commit. The script
  does it, so the prose-writer stays a writer.
- `job reject` from build is out of scope. It goes under Open.
- The review of this plan PR found four gaps, now in the row. The builder never pushes the branch, so the
  pushed check is skipped too. The commit check sits in `check_prose_ready`, which the route also calls, so a
  prose round with no commit goes back to the prose-writer and never loops on a refused gate. A writer with
  nothing to change writes BLOCKED. The PR step first looks up an open PR from the branch, so a retry after a
  half-done move doesn't run `gh pr create` twice. `gh pr create` prints a URL, so the number is read back with
  `gh pr list`, and the fake `gh` in `tests/harness.py` learns `pr create`.
- `.claude/agents/builder.md` gets one line for a job with no build files.
- No glossary term and no ADR: ADR 9's route table already has build → prose.
- Step 8 stays `todo`. #417 runs again, from a fresh job folder, once 8a is merged.

## 2026-12-20: step 8a, a prose-only job leaves build (#421)

Built as the row says. When `owners.build` is empty, `check_build_ready` skips the commit, pushed and open-PR
checks, `builder_ran` counts a READY `build.md` written this round, and `build.move` records no PR. A later
round's build → gate keeps the PR the first prose round recorded. `check_prose_ready` now refuses a branch with no
commit on top of the base, and `advance prose → gate` records the open PR, or runs `gh pr create --draft` with the
spec's title and `Closes #<issue>` when none is open and reads the number back with `open_pr`. `open_pr` moved to
`stages/shared.py`, since ADR 10 bars `prose.py` from importing `build.py`. The title and body go to `gh` as
`--title=` and `--body=`, so a title can't be read as a flag. The fake `gh` learns `pr create`, and the builder
prompt says what to do with an empty `owners.build`.

The new tests in `tests/test_stage_build.py` and `tests/test_stage_prose.py` fail on the old code and pass on the
new; the gate and the reviews come next. Open: a prose-only job blocked in its first prose round and later sent
build → gate reaches the gate with no PR.

Round 2: the adversarial review found that a prose-only build with an unpushed commit reached the gate, since the
pushed check was skipped. Now the three checks are skipped only when the builder made no commit this round
(`builds_branch`). The mutant review's two survivors got tests: a READY `build.md` left from round 1 runs the
builder again, and a recorded PR makes `prose → gate` ask `gh` nothing.

## 2026-12-21: step 9 planned, Where I ran as bullets

The owner found the `## Where I ran` section of the adversarial and mutant reviews hard to read: both briefs ask for
each `Ran:` and `No test:` or `No mutant:` line with no bullet before it, so Markdown joins them into one paragraph
in the dashboard drawer and on GitHub. Step 9 makes the section a bullet list, `- Worktree:` first.

Decisions from the add-step round: the step lives in this plan, though the section began as prose-workflow step 22,
because it covers both reviewers. The fix is in the briefs, not in the dashboard's Markdown renderer, and old review
files stay as they are. The check is strict: only a `- ` bullet line counts, so a bare `Ran:` line, a `*` or `+`
bullet, a numbered line and a fenced line are all refused. That makes a review written before the merge malformed,
so the step runs with no other job in flight and the CHANGELOG gets an Upgrading line. The check doesn't require the
`- Worktree:` line; only the brief asks for it. `.claude/*` and `factory/lib/*` escalate, so the owner merges it.

The plan review found two gaps, both fixed in the row. `review_problem` also judges last round's reviews when a new
round picks its reviewers, so a bare-line review from round 1 reruns its reviewer in round 2: the Upgrading line and
the owner note now say "any round", not only jobs in `review`. And the clean-run rule in `reviewer-mutant.md` asks
for a bare `No mutant:` line outside the layout block, so the briefs task and a grep check now cover it.

## 2026-12-21: step 9, Where I ran as bullets (#454)

Built: both briefs' layout blocks write `## Where I ran` as `- Worktree:`, `- Ran:` and `- No test:` or
`- No mutant:` lines, and the rules say each line starts with exactly `- `. The mutant clean-run rule asks for a
`- No mutant:` line. `review_problem` now matches `- Ran:` or the reviewer's other bullet form after up to three
spaces, and its message names the bulleted forms. The shared test review strings use bullets.

What the tests prove: for both reviewers, `job next` moves a review with only bulleted lines on to approve, and gives
a rewrite prompt naming the bulleted forms to a review whose only lines are bare, a `*` bullet, or a fenced `- Ran:`
line. A `+` bullet, a numbered line and `-Ran:` with no space are refused too. The agent tests pin each brief's three
layout lines and the rule wording. With the old regex put back, five of the new stage tests fail.

## 2026-12-21: step 7b planned, helper files stay in the scratch worktree

Added step 7b. In one factory session, two mutant reviewers ran at once for different jobs (DSB-4 and TST-8a). Each
had its own scratch worktree, but both saved a helper script in the session's shared scratch folder, which neither
brief mentions, and one overwrote the other's. That time the first reviewer's results were already recorded, so
nothing was lost, but a helper overwritten mid-run could give a wrong verdict with no sign of it.

Decisions from the add-step round: the fix is one rule in the mutant and adversarial briefs only, since they are the
agents that write helper files and run in parallel across jobs. Helper files go in the scratch worktree's own git folder
(`rev-parse --absolute-git-dir`, then `scratch/`): it is per job and lens, `git status` doesn't list it, so the mutant
brief's clean-tree check still holds, no project's test runner collects from it, and `git worktree remove --force`
deletes it. The review file stays in the job folder. The rule names a temp or scratchpad folder outside the worktree as forbidden, because the
agents picked that folder themselves. It is a follow-up to 7a and runs after it, since both edit the same paragraph
of both briefs. `.claude/*` escalates, so the owner merges it.

The plan review moved the folder: the round chose the worktree root, but an untracked helper there would make the
mutant brief's `git status` clean check fail, a pytest or jest project could collect a helper named like a test, and
"every output file" could send the review file into the worktree. The git folder avoids all three.

## 2026-12-22: step 7b, helper files stay in the scratch worktree (#469)

The mutant and adversarial briefs now tell the reviewer, right after the `git worktree add` block, to keep every helper
script and scratch output in `$(git -C .worktrees/<job-id>-<lens> rev-parse --absolute-git-dir)/scratch/`, made with
`mkdir -p`, and never in a temp or scratchpad folder outside it. Both briefs say why: the folder is per job and lens, no
test runner collects from it, and `git worktree remove --force` deletes it. The mutant brief adds that `git status`
doesn't list it, so its clean-tree check holds. The review file stays in the job folder, and the adversarial breaking
tests stay in the scratch worktree's tests.

A new test in `tests/test_agent_reviewers.py` reads `## Where you work` in both briefs and finds the brief's own scratch
path after its add line, `mkdir -p`, and the ban sentence, and checks that the other lens's suffix is absent. Swapping a
brief's suffix or deleting its ban sentence makes the test fail.

## 2026-12-22: step 7a, remove a reviewer's scratch worktree (#475)

`advance` in `factory/lib/stages/machine.py` now removes the reviewers' scratch worktrees on every move to `merged` or
`rejected`, whether or not the job's main worktree is still there. One tuple, `SCRATCH_SUFFIXES = ("-mutant",
"-adversarial")`, names them, and each path is exactly `.worktrees/<job-id><suffix>`, with no glob. For each one on
disk it runs `git worktree remove --force`, then deletes what is left (a symlink is unlinked, a folder removed), and
then runs `git worktree prune` once. The git calls don't check their exit code and a failed delete is caught, so the
cleanup never blocks the move. The main worktree's removal and the branch delete are unchanged.

The mutant and adversarial briefs now clear a leftover before their `git worktree add`: `git worktree remove --force`
on the scratch path with its failure ignored, `rm -rf` on the folder, then `git worktree prune`, so a rerun after a
crash starts clean even when git no longer tracks the folder.

New tests in `tests/test_cmd_advance.py` drive `job advance` to `merged` and to `rejected` and check that both scratch
folders are gone and `git worktree list` names neither, also with the main worktree already gone. An untracked
`-mutant` folder is deleted, and a `<job-id>-manual` sibling, a plain folder or a git worktree, survives with its
contents. A new test in `tests/test_agent_reviewers.py` finds the remove, the folder delete and the prune, in that
order, before the add line in both briefs. Without the change, every new test but the sibling one fails.

Round 2: the adversarial review proved that `git worktree remove --force` on a symlinked scratch path follows the link
and removes the worktree it points to. `advance` now unlinks a symlink without calling git, and both briefs delete a
link with `rm` before they would call git. The mutant review's survivors got tests: a non-terminal move keeps the
scratch worktrees, a delete that fails still lets the job reach `merged`, a symlink goes while its target worktree
stays, and a stale entry whose folder is already gone is pruned.

Round 3: a crash during `git worktree add` leaves the scratch worktree locked, and both `remove --force` and `prune`
skip a locked one. `advance` and both briefs now run `git worktree unlock` on the scratch path before the remove. New
tests cover a locked scratch worktree and a dangling symlink at a scratch path.

## 2026-12-22: step 8, the smoke run is done (#348)

Part two of the run, the docs-only job that waited for step 8a. It ran as job 140 on #417, from a fresh job folder,
at the same low risk that routes `mutant`. The job's issue forbade it to edit this plan and this devlog, so the
owner records the result here.

- **Docs-only job, PR #422, merged by the factory.** The only file is `smoke/README.md`, a prose path, so
  `owners.build` was empty. The builder committed nothing and wrote READY, and the prose-writer's one commit was
  the whole change. The draft PR opened after that commit, which is step 8a working as built. Round 1 passed the
  gate, and the code, spec and adversarial reviews passed with no findings. The approver recommended APPROVE.
- **No mutant review ran.** The job folder has no `review-mutant.md` and its `events.jsonl` never mentions the
  mutant lens, so a job with no build files skips it. Done when 3 holds.
- **Cost and time.** One round, 11 minutes and $1.36 for the whole job, none of it a mutant review.

Done when, against the plan:

1. Round 1 of #416 (job 137, PR #418) got `VERDICT: CHANGES` with a `[build] [SURVIVED]` finding for the planted
   gap. Held in part one.
2. Round 2 got `VERDICT: PASS` and listed the replanted mutant as killed. Held in part one.
3. Job 140 reached approve with no `review-mutant.md`. Held here.
4. The mutants planted, the minutes and the cost of each mutant review are in the part one entry: 10 mutants in
   round 1 and 5 in round 2, about 26 seconds each, at $0.084 and $0.086. This entry adds the docs-only job.

Step 8 is done. The two things part one marked to read again in a larger job (a mutant given with no line number,
and round 2 planting new mutants on unchanged lines) stay open, since no run here was large enough to settle them.
