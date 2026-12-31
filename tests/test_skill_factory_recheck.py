"""The factory skill runs the recheck agent last, as a report that never blocks or moves a job."""

import unittest

from tests.harness import SOURCE
from tests.prompt_text import flat

SKILL = ".claude/skills/factory/SKILL.md"


def between(text, start, end):
    i = text.index(start)
    return text[i : text.index(end, i)]


class RecheckSkillTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (SOURCE / SKILL).read_text()
        approve = between(cls.text, "**approve.**", "## Before you start")
        cls.steps = flat(approve[: approve.index("`advance <id> approved` is refused")])
        cls.refused = flat(between(approve, "`advance <id> approved` is refused", "**pr-tour prompt.**"))
        cls.step4 = cls.steps[cls.steps.index("4. **Recheck.**") :]
        cls.owner_merge = flat(between(approve, "If the owner merges a PR while", "\n\n"))
        cls.stopping = flat(between(cls.text, "## Stopping a job's agents", "## Advancing a job"))
        cls.advancing = flat(between(cls.text, "## Advancing a job", "**Retries.**"))
        cls.run_all = flat(between(cls.text, "## /factory run\n", "## /factory run <n>"))
        cls.run_one = flat(between(cls.text, "## /factory run <n>", "## /factory <anything>"))

    def test_steps_in_order(self):
        order = [self.steps.index(s) for s in ("1. **PR body.**", "2. **Merge**", "3. **Tour.**", "4. **Recheck.**")]
        self.assertEqual(order, sorted(order))
        self.assertEqual(self.text.count("4. **Recheck.**"), 1)

    def test_gated_on_the_keys_for_the_three_end_stages(self):
        for word in ("`recheck.enabled` is true in `config.json`", "`recheck.model` (or the model the owner named)",
                     "`merged`, `approved` or `needs-human`", "in the background", "(`subagent_type` `recheck`)",
                     "the prompt `<header> PR: #<pr>.`"):
            self.assertIn(word, self.step4)

    def test_waits_for_the_tour_and_runs_after_a_failed_one_or_a_factory_merge(self):
        self.assertIn("spawn recheck only after the tour returns, fails or is stopped", self.step4)
        self.assertIn("A missing or failed tour never cancels it", self.step4)
        self.assertIn("When step 2 merged the PR, step 3 is skipped but this step still runs", self.step4)
        self.assertIn("If it is `merged`, spawn no pr-tour, skip step 3 and go on to step 4", self.steps)

    def test_return_starts_nothing_and_a_failure_is_one_line_with_no_retry(self):
        self.assertIn("Its return doesn't start `job next`", self.step4)
        self.assertIn("When it fails or writes no `recheck.md`, tell the owner in one line and never retry it",
                      self.step4)
        self.assertIn("It never blocks or moves the job", self.step4)
        self.assertIn("a pr-tour, pr-body or recheck agent's (**approve.**)", self.advancing)

    def test_a_second_pass_waits_and_a_success_is_reported(self):
        self.assertIn("a recheck for it is still running, wait for that one to return before spawning the new one",
                      self.step4)
        self.assertIn("When it returns, give the owner the first line of its reply and the path of `recheck.md`",
                      self.step4)

    def test_runs_for_the_escalation_after_a_refusal(self):
        self.assertIn("step 4 runs for the escalation too", self.refused)

    def test_owner_merge_exception(self):
        for phrase in ("Recheck is the exception to the owner-merge case", "its reader is the owner",
                       "a recheck not yet spawned is still spawned", "a running one is waited for",
                       "Only the owner's word to stop the job stops it"):
            self.assertIn(phrase, self.stopping)
        self.assertIn("except recheck, which that section exempts", self.owner_merge)

    def test_a_recheck_item_given_as_feedback_is_a_numbered_item_with_its_route_tag(self):
        text = flat(self.text)
        for phrase in ("An item of the job's `recheck.md` is the one exception",
                       "write it as a numbered item, `<k>. [build] <title>` or `<k>. [prose] <title>`, with the tag "
                       "from the item's route line",
                       "put its Finding, Where, Test and Done when lines under it, so a `[prose]` item names its file",
                       "Never pass its `###` heading: `job feedback` reads a tag only at the start of a numbered item",
                       "An item whose route is `New step` has no tag, and neither have the owner's own numbered items "
                       "in the same feedback",
                       "ask the owner for each of those tags before you send anything, and add none yourself"):
            self.assertIn(phrase, text)

    def test_pipeline_and_files(self):
        self.assertRegex(self.text, r"\nrecheck \(recheck\.model\) +→ when recheck\.enabled is on, last,")
        self.assertIn("<repo>/factory/jobs/<job-id>/recheck.md", self.text)

    def test_summaries_print_the_first_line_and_path(self):
        self.assertIn("A running recheck counts as running", self.run_all)
        self.assertIn("For each job this run touched whose recheck returned in this run, print its `recheck.md`'s "
                      "first line (`head -1`) and its path", self.run_all)
        self.assertIn("finish only after it returns, and add its `recheck.md`'s first line (`head -1`) and its path",
                      self.run_one)


if __name__ == "__main__":
    unittest.main()
