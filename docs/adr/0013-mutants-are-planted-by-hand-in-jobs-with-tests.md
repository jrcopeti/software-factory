# 13. Mutants are planted by hand, and only in a job with tests

Status: accepted, 2026-12-18. Amended 2026-12-30 ([#618](https://github.com/jrcopeti/software-factory/pull/618)): the builder runs a limited number of marked flips, and the reviewer spot-checks two marks.

Every reviewer the factory had could pass a branch whose tests detect nothing. The gate proves the
tests pass, and the adversarial reviewer looks for inputs that break the code, but neither asks the
opposite question: if this code were wrong, would a test fail? A builder can write a test that
asserts a mock, or one that never reaches the boundary it names, and each review still says PASS.

So the factory gets a mutant reviewer. It reads the tests for gaps, plants one small bug at a time
in the lines the branch changed, runs the tests that cover that line, and reports each bug the tests
let through. Two choices in it need a record.

**The reviewer plants the mutants itself.** Mutation tools are the usual way: StrykerJS, mutmut,
Pitest and the rest make hundreds of mutants and run the suite on each. We don't use one by default,
for three reasons:

- **A tool is tied to a stack and a test runner.** The factory is installed in projects of any
  language. In this repo the tests are `unittest` classes that run real commands in a temporary repo,
  and the Python tool needs `pytest`.
- **A tool needs an install and a config file in the target project,** and leaves output folders the
  gate would then see as a dirty tree.
- **A full run costs mutants times suite time.** The suite here takes minutes. A reviewer that picks
  a few mutants, capped by `mutant.max_mutants`, and runs only the tests that cover each one is
  bounded however large the suite grows.

The cost is real. A tool is systematic and a reviewer is not: it picks the mutants it thinks matter,
and a boundary it doesn't think of is not probed. A PASS from this reviewer means "the mutants I
tried were killed", never "the tests are complete", and its review lists every mutant it planted so
a reader can see what was tried. A project that has a tool set up can name its command in the
`## Mutation` section of `factory/project.md`, and the reviewer runs that on the changed files
instead.

**It runs only in a job with tests.** A reviewer is routed at intake, from the issue's risk, so the
owner can leave it out of low-risk jobs. That happens before any code exists. Whether a routed job
then gets a mutant review is decided each round, from `test_paths` in `factory/config.json`: the job
has tests when its spec lists a file that matches, or its branch changes one. In its first round
with tests the reviewer covers the whole branch. After that it follows the rule every reviewer
follows ([ADR 9](0009-each-round-runs-only-the-work-it-has.md)): it runs when the round changed a
code or test file, or when it said CHANGES in the last round.

We looked at running it on every job that changes code, tests or not. That would also catch code
that landed with no test at all, but a mutant needs a test to run against, and a job with none would
spend a reviewer to say only that. The owner chose the narrower rule. We also
looked at running it in later rounds only when a test file changed. That left a hole: a round that
fixes another reviewer's finding in code alone would never be mutated.

Equivalent mutants get the same care as in the tools. Some mutants change the code without changing
what it does, and no test can kill them. The builder is the one who wants the review green, so it
doesn't get to decide which mutants those are. It writes an equivalent claim, and the reviewer, with
a fresh context and nothing to gain, tries to kill the mutant in the next round. No exclusion
comment is ever written into the source.

**Amendment, 2026-12-30: the builder flips a few items and marks them.** The builder now flips the
items it is least sure of, at most `mutant.max_mutants` a round, in a scratch worktree, and marks each
flip whose test failed under `## Branch tests`. The reviewer spot-checks two marks and plants its other
mutants elsewhere first. We changed this because in jobs 189 to 197 most builders flipped every item,
most of the reviewer's mutants landed on the same lines, and none of the 13 round-1 survivors was one
of those flips. A failed spot check makes the reviewer ignore the marks for that round. The rule on
equivalent claims stands.
