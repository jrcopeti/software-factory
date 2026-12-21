"""Tests of the review reports the reviewers write."""

import unittest

from tests.harness import Env
from tests.stage_env import ADVERSARIAL_PASS, WHERE_I_RAN

JOB = "001-add-dark-mode"
ROUTED = {"reviewers": {"code": "sonnet", "spec": "sonnet", "adversarial": "sonnet"}}
OWNERS = {"prose": [], "build": ["app.py"]}


class MissingReviewTest(Env):
    def test_refusal_names_each_missing_reviewer_and_next_actions(self):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=OWNERS)
        self.write_intake()
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "round-1" / "review-code.md").write_text("PASS\n")
        before = self.job_bytes()
        res = self.job("advance", JOB, "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("next picks review, not approve", res.stderr)
        self.assertIn("run: reviewer-code, reviewer-spec, reviewer-adversarial", res.stderr)
        self.assertIn("reviewer-spec: Write round-1/review-spec.md now.", res.stderr)
        self.assertIn("reviewer-adversarial: Write round-1/review-adversarial.md now.", res.stderr)
        self.assertIn("reviewer-code: Rewrite round-1/review-code.md: no verdict on the first line.", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_needs_human_is_legal_while_a_review_is_missing(self):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=OWNERS)
        self.write_intake()
        self.set_pr(5)
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "round-1" / "review-code.md").write_text("PASS\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("adversarial", decision)


class MalformedReviewTest(Env):
    def setup_round(self, **reviews):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=OWNERS)
        self.write_intake()
        self.set_pr(5)
        (self.job_dir(JOB) / "round-1").mkdir()
        for r, text in reviews.items():
            (self.job_dir(JOB) / "round-1" / f"review-{r}.md").write_text(text)

    def test_needs_human_is_legal_while_a_review_is_malformed(self):
        self.setup_round(code="VERDICT: PASS\n", spec="VERDICT: PASS\n", adversarial="oops\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("malformed", decision)
        self.assertIn("adversarial", decision)
        self.assertNotIn("code", decision.split("malformed", 1)[1])

    def test_refusal_names_the_malformed_file_and_next_action(self):
        self.setup_round(code="VERDICT: PASS\n", spec="VERDICT: PASS\n", adversarial="oops\n")
        before = self.job_bytes()
        for stage in ("approve", "build"):
            res = self.job("advance", JOB, stage)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("run: reviewer-adversarial", res.stderr)
            self.assertIn("Rewrite round-1/review-adversarial.md: no verdict on the first line.", res.stderr)
            self.assertEqual(self.job_bytes(), before)

    def test_missing_and_malformed_are_both_named(self):
        self.setup_round(code="oops\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("missing", decision)
        self.assertIn("malformed", decision)
        self.assertIn("adversarial", decision)
        self.assertIn("spec", decision.split("missing", 1)[1])
        self.assertIn("code", decision)


PASS = "VERDICT: PASS\n\n## Findings\nNone.\n"


class TaggedFindingsTest(Env):
    def setup_round(self, owners=None, **reviews):
        self.write_job(stage="review", round=1, pr=5, agents=ROUTED, owners=owners or OWNERS,
                       branch="test/issue-1-x")
        self.write_intake()
        self.set_pr(5)
        self.make_worktree(JOB)
        (self.job_dir(JOB) / "round-1").mkdir()
        reviews = {"code": PASS, "spec": PASS, "adversarial": ADVERSARIAL_PASS, **reviews}
        for r, text in reviews.items():
            (self.job_dir(JOB) / "round-1" / f"review-{r}.md").write_text(text)

    def assert_malformed(self, findings, reason):
        self.setup_round(code=f"VERDICT: CHANGES\n\n## Findings\n{findings}\n")
        before = self.job_bytes()
        for stage in ("approve", "build"):
            res = self.job("advance", JOB, stage)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(f"Rewrite round-1/review-code.md: {reason}", res.stderr)
            self.assertEqual(self.job_bytes(), before)

    def test_untagged_finding_is_malformed(self):
        self.assert_malformed("1. app.py:3 Fix the bug.", "finding 1 has tag none, not [build] or [prose]")

    def test_unknown_tag_is_malformed(self):
        self.assert_malformed("1. [build] app.py:3 Fix it.\n2. [docs] README.md Say so.",
                              "finding 2 has tag [docs], not [build] or [prose]")

    def test_prose_finding_naming_no_prose_file_is_malformed(self):
        self.assert_malformed("1. [prose] app.py:3 Reword the help.",
                              "[prose] finding 1 names no file in owners.prose (it is empty)")

    def test_changes_without_findings_is_malformed(self):
        self.assert_malformed("None.", "no tagged finding under `## Findings`")

    def test_valid_build_and_prose_findings_go_to_build(self):
        owners = {"prose": ["README.md"], "build": ["app.py"]}
        self.setup_round(owners=owners, code=(
            "VERDICT: CHANGES\n\n## Findings\n1. [build] app.py:3 Fix the bug.\n"
            "2. [prose] The install steps are wrong.\n   See README.md:10.\n"))
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual(self.job_state()["round"], 2)

    def test_all_pass_without_findings_goes_to_approve(self):
        self.setup_round()
        head = self.git("rev-parse", "HEAD", cwd=self.repo / ".worktrees" / JOB)
        (self.job_dir(JOB) / "round-1" / "checks.md").write_text(f"GATE: PASS\nCOMMIT: {head}\n")
        res = self.job("advance", JOB, "approve")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approve")

    def test_adversarial_findings_tagged_before_the_marker_are_well_formed(self):
        self.setup_round(adversarial=(
            "VERDICT: CHANGES\n\n## Caused by this change\n1. [build] [PROVED] Crash on empty input.\n"
            "\n## Found, not caused by this change\n1. [PROVED] Old bug.\n" + WHERE_I_RAN))
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "build")

    def test_numbered_line_in_a_code_fence_is_not_a_finding(self):
        self.setup_round(adversarial=(
            "VERDICT: CHANGES\n\n## Caused by this change\n1. [build] [PROVED] Steps. Test:\n"
            "   ```\n2. not a finding, output of a command\n   ```\n" + WHERE_I_RAN))
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "build")

    def test_heading_in_a_code_fence_does_not_end_the_findings(self):
        self.assert_malformed("1. [build] app.py:3 Example:\n```\n## Notes\n```\n2. app.py:9 Untagged.",
                              "finding 2 has tag none, not [build] or [prose]")

    def test_other_fence_marker_does_not_close_a_fence(self):
        self.setup_round(adversarial=(
            "VERDICT: CHANGES\n\n## Caused by this change\n1. [build] [PROVED] Output:\n"
            "```\n~~~ separator\n2. line of output\n```\n" + WHERE_I_RAN))
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_inline_triple_backticks_do_not_open_a_fence(self):
        self.assert_malformed("1. [build] app.py:3 Fix the call:\n```a`b``` is the bad call.\n2. app.py:9 Untagged.",
                              "finding 2 has tag none, not [build] or [prose]")

    def assert_adversarial_malformed(self, review, reason):
        self.setup_round(adversarial=review)
        before = self.job_bytes()
        res = self.job("next", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f"reviewer-adversarial: Rewrite round-1/review-adversarial.md: {reason}.", res.stdout)
        self.assertEqual(self.job_bytes(), before)

    def assert_adversarial_accepted(self, review):
        self.setup_round(adversarial=review)
        head = self.git("rev-parse", "HEAD", cwd=self.repo / ".worktrees" / JOB)
        (self.job_dir(JOB) / "round-1" / "checks.md").write_text(f"GATE: PASS\nCOMMIT: {head}\n")
        self.assertIn("stage: approve", self.job("next", JOB).stdout.splitlines())
        res = self.job("advance", JOB, "approve")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approve")

    def test_adversarial_pass_without_where_i_ran_is_malformed(self):
        self.assert_adversarial_malformed("VERDICT: PASS\n\n## Hunted, nothing broke\nEverything.\n",
                                          "no `## Where I ran` section")

    def test_adversarial_changes_without_where_i_ran_is_malformed(self):
        self.assert_adversarial_malformed("VERDICT: CHANGES\n\n## Caused by this change\n1. [build] [PROVED] Crash.\n",
                                          "no `## Where I ran` section")

    def test_where_i_ran_without_a_ran_or_no_test_line_is_malformed(self):
        self.assert_adversarial_malformed(
            f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-adversarial\nI ran the suite, all green.\n"
            "+ Ran: a plus bullet\n1. Ran: a numbered line\n-Ran: no space\n",
            "no `- Ran:` or `- No test:` line under `## Where I ran`")

    def test_where_i_ran_with_only_bare_lines_is_malformed(self):
        self.assert_adversarial_malformed(
            f"VERDICT: PASS\n\n## Where I ran\n.worktrees/{JOB}-adversarial\nRan: python3 t.py → OK\n"
            "No test: README.md → prose\n",
            "no `- Ran:` or `- No test:` line under `## Where I ran`")

    def test_where_i_ran_with_only_a_star_bullet_is_malformed(self):
        self.assert_adversarial_malformed(
            "VERDICT: PASS\n\n## Where I ran\n* Ran: python3 t.py → OK\n",
            "no `- Ran:` or `- No test:` line under `## Where I ran`")

    def test_where_i_ran_with_only_a_fenced_bullet_is_malformed(self):
        self.assert_adversarial_malformed(
            "VERDICT: PASS\n\n## Where I ran\n```\n- Ran: python3 t.py → OK\n```\n",
            "no `- Ran:` or `- No test:` line under `## Where I ran`")

    def test_where_i_ran_with_a_ran_line_is_accepted(self):
        self.assert_adversarial_accepted(
            f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-adversarial\n- Ran: python3 t.py → OK\n")

    def test_where_i_ran_with_only_no_test_lines_is_accepted(self):
        self.assert_adversarial_accepted(
            f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-adversarial\n"
            "- No test: app.py → only a comment changed\n- No test: README.md → prose\n")

    def test_where_i_ran_with_a_ran_line_indented_one_space_is_accepted(self):
        self.assert_adversarial_accepted(f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-adversarial\n"
                                         " - Ran: python3 t.py → OK\n")

    def test_where_i_ran_with_a_ran_line_indented_three_spaces_is_accepted(self):
        self.assert_adversarial_accepted(f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-adversarial\n"
                                         "   - Ran: python3 t.py → OK\n")

    def test_where_i_ran_with_no_colon_after_the_label_is_malformed(self):
        self.assert_adversarial_malformed(
            "VERDICT: PASS\n\n## Where I ran\n- Ran the tests, all green\n- No test README.md\n",
            "no `- Ran:` or `- No test:` line under `## Where I ran`")

    def assert_mutant(self, review, reason=None):
        self.write_job(stage="review", round=1, pr=5, owners=OWNERS, branch="test/issue-1-x",
                       agents={"reviewers": {"code": "sonnet", "mutant": "sonnet"}})
        self.write_intake()
        self.set_pr(5)
        self.make_worktree(JOB)
        (self.job_dir(JOB) / "round-1").mkdir()
        (self.job_dir(JOB) / "round-1" / "review-code.md").write_text(PASS)
        (self.job_dir(JOB) / "round-1" / "review-mutant.md").write_text(review)
        head = self.git("rev-parse", "HEAD", cwd=self.repo / ".worktrees" / JOB)
        (self.job_dir(JOB) / "round-1" / "checks.md").write_text(f"GATE: PASS\nCOMMIT: {head}\n")
        before = self.job_bytes()
        res = self.job("next", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        if reason:
            self.assertIn(f"reviewer-mutant: Rewrite round-1/review-mutant.md: {reason}.", res.stdout)
            self.assertEqual(self.job_bytes(), before)
        else:
            self.assertIn("stage: approve", res.stdout.splitlines())

    def test_mutant_pass_without_where_i_ran_is_malformed(self):
        self.assert_mutant("VERDICT: PASS\n\n## Mutants\nNone.\n", "no `## Where I ran` section")

    def test_mutant_changes_without_where_i_ran_is_malformed(self):
        self.assert_mutant("VERDICT: CHANGES\n\n## Findings\n1. [build] [SURVIVED] Off by one.\n",
                           "no `## Where I ran` section")

    def test_mutant_where_i_ran_without_a_ran_or_no_mutant_line_is_malformed(self):
        self.assert_mutant(
            f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-mutant\nI ran the tests, all green.\n"
            "- No test: app.py → the adversarial form\n+ Ran: a plus bullet\n1. Ran: a numbered line\n",
            "no `- Ran:` or `- No mutant:` line under `## Where I ran`")

    def test_mutant_where_i_ran_with_only_bare_lines_is_malformed(self):
        self.assert_mutant(f"VERDICT: PASS\n\n## Where I ran\n.worktrees/{JOB}-mutant\nRan: python3 t.py → OK\n"
                           "No mutant: README.md → Markdown gets only the static pass\n",
                           "no `- Ran:` or `- No mutant:` line under `## Where I ran`")

    def test_mutant_where_i_ran_with_only_a_star_bullet_is_malformed(self):
        self.assert_mutant("VERDICT: PASS\n\n## Where I ran\n* Ran: python3 t.py → OK\n",
                           "no `- Ran:` or `- No mutant:` line under `## Where I ran`")

    def test_mutant_where_i_ran_with_only_a_fenced_bullet_is_malformed(self):
        self.assert_mutant("VERDICT: PASS\n\n## Where I ran\n```\n- Ran: python3 t.py → OK\n```\n",
                           "no `- Ran:` or `- No mutant:` line under `## Where I ran`")

    def test_mutant_where_i_ran_with_a_ran_line_is_accepted(self):
        self.assert_mutant(f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-mutant\n"
                           "- Ran: python3 t.py → OK\n")

    def test_mutant_where_i_ran_with_only_no_mutant_lines_is_accepted(self):
        self.assert_mutant(f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-mutant\n"
                           "- No mutant: README.md → Markdown gets only the static pass\n")

    def test_mutant_where_i_ran_with_a_ran_line_indented_one_space_is_accepted(self):
        self.assert_mutant(f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-mutant\n"
                           " - Ran: python3 t.py → OK\n")

    def test_mutant_where_i_ran_with_a_no_mutant_line_indented_three_spaces_is_accepted(self):
        self.assert_mutant(f"VERDICT: PASS\n\n## Where I ran\n- Worktree: .worktrees/{JOB}-mutant\n"
                           "   - No mutant: README.md → Markdown\n")

    def test_mutant_where_i_ran_with_no_colon_after_the_label_is_malformed(self):
        self.assert_mutant("VERDICT: PASS\n\n## Where I ran\n- Ran the tests, all green\n- No mutant README.md\n",
                           "no `- Ran:` or `- No mutant:` line under `## Where I ran`")

    def test_prose_reason_lists_the_prose_files(self):
        self.setup_round(owners={"prose": ["README.md", "docs/agents.md"], "build": ["app.py"]},
                         code="VERDICT: CHANGES\n\n## Findings\n1. [prose] app.py:3 Reword the help.\n")
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("[prose] finding 1 names no file in owners.prose (README.md, docs/agents.md)", res.stderr)

    def test_needs_human_is_legal_while_a_review_has_a_bad_tag(self):
        self.setup_round(spec="VERDICT: CHANGES\n\n## Findings\n1. [Prose] README.md Fix it.\n")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertIn("malformed", decision)
        self.assertIn("spec (finding 1 has tag [Prose], not [build] or [prose])", decision)


if __name__ == "__main__":
    unittest.main()
