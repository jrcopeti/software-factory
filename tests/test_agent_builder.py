"""Tests of the builder agent's answer to a mutant review."""

import re
import unittest
from pathlib import Path


class BuilderMutantAnswerTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def setUp(self):
        self.builder = (self.ROOT / ".claude" / "agents" / "builder.md").read_text()
        self.flat = " ".join(self.builder.split())  # the prompt's words, free of its line breaks

    def rule(self, start):
        """The flattened bullet of the mutant section that starts with start."""
        return start + re.split(r" - | ## ", self.flat.split(start, 1)[1], maxsplit=1)[0]

    def test_a_survivor_is_fixed_with_a_test_of_the_business_outcome(self):
        rule = self.rule("A `[SURVIVED]` finding")
        self.assertIn("asserts the business outcome the finding names, through the public entry point", rule)
        self.assertIn("Never write a test that asserts the mutant's own behaviour", rule)
        self.assertIn("never change the source line", rule)

    def test_an_equivalent_mutant_gets_a_claim_and_no_exclusion_comment(self):
        rule = self.rule("When no input can tell the mutant from the code")
        self.assertIn("`## Equivalent claims` in `build.md`", rule)
        self.assertIn("finding's number and round", rule)
        self.assertIn("why no input tells them apart", rule)
        self.assertIn("in isolation or only for the current callers", rule)
        self.assertIn("Never add an exclusion comment to the source", rule)
        self.assertIn("never mark that finding fixed", rule)

    def test_a_reasoned_gap_is_fixed_with_the_test_it_asks_for(self):
        self.assertEqual(self.rule("A `[REASONED]`"), "A `[REASONED]` finding is fixed with the test it asks for.")

    def test_the_template_places_the_claims_before_the_log_and_only_with_a_claim(self):
        template = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("```", 1)[0]
        self.assertRegex(template, r"## Validation\n.*\n\n## Equivalent claims\nOnly when there is a claim.*\n\n## Log")

    def test_builder_and_mutant_reviewer_use_the_same_heading(self):
        reviewer = (self.ROOT / ".claude" / "agents" / "reviewer-mutant.md").read_text()
        for text in (self.builder, reviewer):
            self.assertIn("`## Equivalent claims`", text)


if __name__ == "__main__":
    unittest.main()
