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
