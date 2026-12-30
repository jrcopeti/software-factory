"""Tests of the builder agent's base-branch rule, its answer to a mutant review and its branch tests list."""

import re
import unittest
from pathlib import Path

from tests.prompt_text import flat, section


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


class BuilderOpenPrTest(unittest.TestCase):
    AGENTS = Path(__file__).resolve().parents[1] / ".claude" / "agents"

    def setUp(self):
        self.part = flat(section((self.AGENTS / "builder.md").read_text(), "## Commit, push, PR"))

    def test_the_pr_is_opened_with_the_main_checkouts_job(self):
        self.assertIn('`<main checkout>/factory/bin/job open-pr <job-id> --title "<spec title>" --body-file <file>`', self.part)
        self.assertIn("Run the main checkout's script, never the worktree's copy.", self.part)
        self.assertIn("reword the text it names and run it again", self.part)

    def test_no_agent_prompt_names_the_gh_command(self):
        self.assertEqual([p.name for p in self.AGENTS.glob("*.md") if "gh pr create" in flat(p.read_text())], [])

    def test_a_push_leak_push_refuses_is_rewritten_and_not_blocked_as_foreign_commits(self):
        self.assertIn("A push refused with a `leak-push:` line", self.part)
        self.assertIn("It is not the rejected push of the Build section: nothing was pushed", self.part)
        self.assertIn("redo the unpushed commits, so that none of them holds it", self.part)
        self.assertIn("without any path or brain file name", self.part)
        self.assertIn("Never use `--no-verify`.", self.part)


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

    def test_the_section_is_only_for_a_feedback_round_with_nothing_to_commit(self):
        for term in ("the owner's feedback started the round", "nothing needs a commit", "an open finding",
                     "a failed gate", "leave the section out", "started by a review can't use it"):
            self.assertIn(term, self.rules)

    def test_each_feedback_item_gets_a_reason_outside_a_fence(self):
        for term in ("a reason for each feedback item", "`job brief-add`", "Fenced text doesn't count"):
            self.assertIn(term, self.rules)

    def test_every_criterion_is_checked_again_on_head(self):
        self.assertIn("every acceptance criterion again on HEAD", self.rules)

    def test_a_review_that_wants_only_an_answer_goes_to_the_owner(self):
        self.assertIn("wants only an answer", self.rules)
        self.assertIn("`STATUS: BLOCKED`", self.rules)

    def test_the_heading_goes_before_the_log_and_never_in_the_template(self):
        self.assertIn("between `## Validation` and `## Log`", self.rules)
        template = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("```", 1)[0]
        self.assertNotIn("## No change", template)


class BuilderBranchTestsTest(unittest.TestCase):
    """The builder names, for each branch in the code it adds or changes, the test that fails when it is flipped."""

    LINE = "- <file>:<line> <what> → <test name>"

    def setUp(self):
        self.builder = (Path(__file__).resolve().parents[1] / ".claude" / "agents" / "builder.md").read_text()
        self.testing = flat(section(self.builder, "## Test"))
        self.template, after = self.builder.split("```markdown\nSTATUS: READY", 1)[1].split("\n```\n", 1)
        [bullet] = [b for b in re.split(r"\n(?=- )|\n\n", after) if b.startswith("- `## Branch tests`")]
        self.bullet = flat(bullet)

    def test_each_changed_item_has_a_test_that_fails_on_its_flip(self):
        self.assertIn("Before `STATUS: READY`", self.testing)
        self.assertIn("each condition, `except` type, boundary number and default or config value that the job "
                      "branch's diff adds or changes, in code that has tests, has one test that fails when the item "
                      "is flipped", self.testing)

    def test_each_kind_of_item_has_its_flip(self):
        for flip in ("- a condition: negated", "- an `except` type: swapped for another type",
                     "- a boundary number: moved by one", "- a default or config value: changed"):
            with self.subTest(flip):
                self.assertIn(flip, self.testing)

    def test_a_flip_by_hand_only_checks_an_unsure_test_and_is_never_committed(self):
        self.assertIn("Flip a line by hand only to check a test you are unsure of, and never commit a flip.",
                      self.testing)

    def test_the_template_has_the_section_between_validation_and_the_log(self):
        heads = re.findall(r"(?m)^## .+$", self.template)
        at = heads.index("## Validation")
        self.assertEqual(heads[at:at + 3], ["## Validation", "## Branch tests", "## Log"])
        self.assertEqual(section(self.template, "## Branch tests").strip(), self.LINE)

    def test_one_line_per_item_across_the_whole_diff_and_every_round(self):
        self.assertIn(f"one line per item of the flip rule under \"Test\", as `{self.LINE}`", self.bullet)
        self.assertIn("covers the job branch's whole diff against the base, so a later round keeps the list and adds "
                      "its own lines", self.bullet)

    def test_a_later_round_corrects_and_drops_stale_lines(self):
        self.assertIn("It also corrects each line number or test name that changed, and drops an item that is no "
                      "longer in the diff.", self.bullet)

    def test_an_item_no_test_can_tell_gives_the_reason(self):
        self.assertIn("List each item with its test, or the reason no test can tell, under `## Branch tests`",
                      self.testing)
        self.assertIn("An item no test can tell from its flip gives the reason in place of the test name.", self.bullet)

    def test_none_without_such_an_item_or_without_tests(self):
        self.assertIn("Write `None.` when the diff adds or changes no such item, and in a project with no file "
                      "matching `test_paths`", self.bullet)


if __name__ == "__main__":
    unittest.main()
