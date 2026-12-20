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
