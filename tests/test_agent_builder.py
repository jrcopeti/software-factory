"""Tests of the builder agent's base-branch rule and its answer to a mutant review."""

import re
import unittest
from pathlib import Path

from tests.prompt_text import section


class BuilderBaseBranchTest(unittest.TestCase):
    def test_the_builder_never_brings_the_base_in(self):
        flat = " ".join((Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text().split())
        self.assertIn("Never merge, rebase onto, cherry-pick from or squash-merge the base branch", flat)
        self.assertIn("When the work needs something from the base, write `STATUS: BLOCKED` and name it.", flat)
        self.assertIn("undo it only while it is unpushed, and never force-push", flat)
        self.assertNotIn("resolving merge conflicts", flat)

    def test_a_blocked_builder_leaves_a_clean_pushed_branch(self):
        flat = " ".join((Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text().split())
        self.assertIn("First leave the worktree clean and the branch pushed", flat)

    def test_a_builder_whose_push_is_rejected_blocks_instead_of_taking_the_commits_in(self):
        flat = " ".join((Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text().split())
        self.assertIn("don't pull, merge or fast-forward them", flat)
        self.assertIn("leave it unpushed, and write `STATUS: BLOCKED` with that reason", flat)


class BuilderMutantAnswerTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def setUp(self):
        self.builder = (self.ROOT / ".claude" / "agents" / "builder.md").read_text()
        self.flat = " ".join(self.builder.split())  # the prompt's words, free of its line breaks

    def rule(self, start):
        """The flattened bullet of the mutant section that starts with start."""
        return " ".join((start + re.split(r"\n- |\n\n", self.builder.split(start, 1)[1], maxsplit=1)[0]).split())

    def test_a_survivor_is_fixed_with_a_test_of_the_business_outcome(self):
        rule = self.rule("A `[SURVIVED]` finding")
        self.assertIn("asserts the business outcome the finding names, through the public entry point", rule)
        self.assertIn("Never write a test that asserts the mutant's own behaviour", rule)
        self.assertIn("never change the source line", rule)

    def test_an_equivalent_mutant_gets_a_claim_and_no_exclusion_comment(self):
        rule = self.rule("When no input can tell the mutant from the code")
        self.assertIn("add a numbered entry under `## Equivalent claims` in `build.md`", rule)
        self.assertIn("finding's number and round", rule)
        self.assertIn("why no input tells them apart", rule)
        self.assertIn("in isolation or only for the current callers", rule)
        self.assertIn("Never add an exclusion comment to the source", rule)
        self.assertIn("never mark that finding fixed", rule)

    def test_a_reasoned_gap_is_fixed_with_the_test_it_asks_for(self):
        self.assertEqual(self.rule("A `[REASONED]`"), "A `[REASONED]` finding is fixed with the test it asks for.")

    def test_claims_go_before_the_log_only_with_a_claim_and_never_as_template_text(self):
        template = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("```", 1)[0]
        self.assertNotIn("## Equivalent claims", template)
        self.assertIn("Only when there is a claim, add a `## Equivalent claims` section between `## Validation` and "
                      "`## Log`", self.flat)
        self.assertIn('With no claim, leave the heading out, and never write "None" under it.', self.flat)
        self.assertNotIn("any text under it counts", self.flat)

    def test_only_numbered_claims_for_every_survivor_leave_build_and_only_when_the_mutant_alone_asked(self):
        self.assertIn("Only numbered entries count as claims. A READY `build.md` with claims leaves build without a "
                      "commit only when every mutant finding has its own numbered claim, none is `[REASONED]`, the "
                      "mutant review was the only review that asked for changes, and the owner's feedback didn't "
                      "start the round.", self.flat)

    def test_a_claim_answers_only_its_own_finding(self):
        self.assertIn("A claim answers only its own finding. Every other finding, from any review, still needs its fix, "
                      "committed and pushed.", self.flat)

    def test_builder_and_mutant_reviewer_use_the_same_heading(self):
        reviewer = (self.ROOT / ".claude" / "agents" / "reviewer-mutant.md").read_text()
        for text in (self.builder, reviewer):
            self.assertIn("`## Equivalent claims`", text)


class BuilderNoChangeTest(unittest.TestCase):
    def setUp(self):
        self.builder = (Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text()
        self.rules = " ".join(section(self.builder, "## Answer feedback that needs no code change").split())

    def test_each_feedback_item_is_answered_with_its_reason(self):
        self.assertIn("When the owner's feedback started the round, none of it needs a code change", self.rules)
        self.assertIn("Commit nothing, and write a `## No change` section in `build.md` that answers each feedback "
                      "item with the reason", self.rules)
        self.assertIn("Answer an item passed on with `job brief-add` by saying so, also a `[prose]` item that "
                      "`job feedback` passed on.", self.rules)

    def test_every_criterion_is_checked_again_on_head(self):
        self.assertIn("Check every acceptance criterion again on HEAD.", self.rules)

    def test_the_section_never_skips_work_the_feedback_asks_for(self):
        self.assertIn("Never use the section to skip work the feedback asks for. When any item needs a code change, "
                      "make it, commit it and leave the section out.", self.rules)

    def test_an_open_finding_is_fixed_unless_the_feedback_settles_it(self):
        self.assertIn("and no earlier `[build]` finding that needs a code change is still open, unless the feedback "
                      'settles that finding (for example "leave it as it is"):', self.rules)
        self.assertIn("When an earlier `[build]` finding that needs a code change is still open and the feedback "
                      "doesn't settle it, fix the finding, commit it and leave the section out.", self.rules)

    def test_an_open_finding_that_needs_only_an_answer_is_answered_in_the_section(self):
        self.assertIn("An open finding that needs only an answer, such as a feedback item nobody answered, doesn't rule "
                      "the section out: give that answer under `## No change` too.", self.rules)

    def test_an_open_equivalent_mutant_is_claimed_beside_the_section(self):
        self.assertIn("An equivalent mutant's answer goes under `## Equivalent claims` instead, where the mutant "
                      "reviewer judges it, and `## No change` still answers the feedback.", self.rules)
        self.assertIn("In a round the feedback started, claims alone never leave build without a commit. The answers "
                      "under `## No change` do, with any claims beside them.", " ".join(self.builder.split()))

    def test_a_failed_gate_is_fixed_and_the_section_kept(self):
        self.assertIn("A failed gate is the one reason to commit in such a round: the failure your prompt says the round "
                      "began at, or a fix pass in the same round.", self.rules)
        self.assertIn("Fix and commit what is yours to fix, name it in the round's Log and keep the section", self.rules)

    def test_a_review_that_wants_only_an_answer_goes_to_the_owner(self):
        self.assertIn("make the code change the item needs. When it needs none, give the answer in the round's Log. "
                      "When nothing else in the round needs a commit, never make one just to leave build: write "
                      "`STATUS: BLOCKED` with the answer under `## Blocked`", self.rules)

    def test_a_review_round_and_fenced_text_do_not_count(self):
        self.assertIn("A round started by a review can't use the section, and text inside a code fence doesn't count.",
                      self.rules)

    def test_the_heading_goes_before_the_log_and_never_in_the_template(self):
        template = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("```", 1)[0]
        self.assertNotIn("## No change", template)
        flat = " ".join(self.builder.split())
        self.assertIn("`## No change` section between `## Validation` and `## Log`. Leave the heading out of every other "
                      'round, including a later rewrite of `build.md`, and never write "None" under it.', flat)


if __name__ == "__main__":
    unittest.main()
