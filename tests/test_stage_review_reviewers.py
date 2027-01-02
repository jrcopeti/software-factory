"""ADR 9's fewer reviewers: round 1 and a round that changed code run every routed reviewer; a prose-only round
runs spec plus each reviewer that said VERDICT: CHANGES last round."""

import json
import unittest

from tests.stage_env import ADVERSARIAL_PASS, BRANCH, JOB, OWNERS, PROSE_OWNERS, WHERE_I_RAN, NextEnv

ROUTED = {"reviewers": {"code": "sonnet", "spec": "sonnet", "adversarial": "sonnet"}}
EVERY = "reviewer-code, reviewer-spec, reviewer-adversarial"
PASS = "VERDICT: PASS\n"
CODE_CHANGES = "VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n"
MUTANT_ROUTED = {"reviewers": {"code": "sonnet", "spec": "sonnet", "mutant": "sonnet"}}
EVERY_WITH_MUTANT = "reviewer-code, reviewer-spec, reviewer-mutant"
TESTED_OWNERS = {"prose": ["README.md"], "build": ["app.py", "tests/test_app.py"]}
MUTANT_RAN = f"\n## Where I ran\n- Worktree: .worktrees/{JOB}-mutant\n- Ran: python3 -m unittest → OK\n"
MUTANT_PASS = "VERDICT: PASS\n" + MUTANT_RAN
MUTANT_CHANGES = "VERDICT: CHANGES\n\n## Findings\n1. [build] [SURVIVED] app.py:1 x = 1 → x = 0\n" + MUTANT_RAN


class FewerReviewersTest(NextEnv):

    def round_two(self, owners=PROSE_OWNERS, code=CODE_CHANGES, spec=PASS, adversarial=ADVERSARIAL_PASS):
        """A job in gate in round 2, its round starting at the worktree's HEAD, which round 1's gate passed, with
        these round-1 reviews."""
        self.at("gate", pr=5, round=2, agents=ROUTED, owners=owners)
        self.start_round_two()
        for r, text in {"code": code, "spec": spec, "adversarial": adversarial}.items():
            self.write(f"round-1/review-{r}.md", text)

    def start_round_two(self):
        """Round 2 starts at HEAD, the commit round 1's gate passed."""
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.checks("PASS", 1)

    def gate_passes(self, run, reviews):
        """next at a passed gate names run, and advance sets job.reviews to reviews, all pending."""
        self.checks("PASS", self.job_state()["round"])
        self.assert_next("review", run, f"<header> Review round {self.job_state()['round']}.")
        self.assertEqual(self.job_state()["reviews"], {r: "pending" for r in reviews})

    def test_round_one_names_every_routed_reviewer(self):
        self.at("gate", pr=5, agents=ROUTED)
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_prose_only_round_names_spec_and_the_reviewers_that_said_changes(self):
        self.round_two(code=PASS,
                       adversarial="VERDICT: CHANGES\n\n## Caused by this change\n1. [prose] README.md reword it\n" + WHERE_I_RAN)
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-spec, reviewer-adversarial", ["spec", "adversarial"])

    def test_prose_only_round_leaves_out_a_reviewer_that_passed(self):
        self.round_two()
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])

    def test_a_code_change_names_every_routed_reviewer(self):
        self.round_two()
        self.push({"README.md": "# Reworded\n", "app.py": "x = 2\n"})
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_code_merged_in_from_the_base_counts_as_prose_only(self):
        self.round_two()
        self.base_commit({"other.py": "y = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])

    def round_two_on_a_conflict(self, ours, theirs):
        """Round 1 passed its gate with ours, then feedback starts round 2 on the conflict merge with theirs. Main
        had lib.py before the branch."""
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"lib.py": "fixed = False\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.round_two()
        self.push(ours)
        self.checks("PASS", 1)
        self.base_commit(theirs)
        self.write_job(**{**self.job_state(), "round": 1})
        self.on_conflict_merge()

    def in_gate(self):
        self.write_job(**{**self.job_state(), "stage": "gate"})

    def test_a_conflicted_code_file_settled_as_the_branch_had_it_names_every_routed_reviewer(self):
        self.round_two_on_a_conflict({"app.py": "x = 2\n"}, {"app.py": "x = 'main'\n"})
        self.push({"app.py": "x = 2\n"})
        self.in_gate()
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_old_code_put_back_beside_a_prose_conflict_names_every_routed_reviewer(self):
        self.round_two_on_a_conflict({"README.md": "# Ours\n"}, {"README.md": "# Base\n", "lib.py": "fixed = True\n"})
        self.take_base_version("README.md")
        self.push({"lib.py": "fixed = False\n"})
        self.in_gate()
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_code_merged_in_from_the_base_counts_as_prose_only_after_branch_code_in_round_one(self):
        self.round_two()
        self.push({"app.py": "x = 2\n"})  # round 1's reviewed change, to a file the base never touches
        self.start_round_two()
        self.base_commit({"other.py": "y = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])

    def test_a_base_merge_that_drops_the_branch_change_names_every_routed_reviewer(self):
        self.round_two(code=PASS)
        self.base_commit({"core.py": "a = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"core.py": "a = 2\n"})  # round 1's reviewed change
        self.start_round_two()
        self.base_commit({"core.py": "a = 3\n"})
        self.git("merge", "-q", "--no-edit", "-X", "theirs", "origin/main", cwd=self.wt)  # keeps the base's version
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_a_build_finding_is_rechecked_when_the_builder_committed_nothing(self):
        self.round_two(owners=OWNERS)
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])

    def test_no_spec_and_no_changes_names_every_routed_reviewer(self):
        self.round_two(code=PASS)
        self.write_job(**{**self.job_state(), "agents": {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}})
        self.gate_passes("reviewer-code, reviewer-adversarial", ["code", "adversarial"])

    def test_approve_with_only_the_picked_reviews(self):
        self.round_two()
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.write("round-2/review-spec.md", PASS)
        self.assert_next("review", "reviewer-code", "reviewer-code: Write round-2/review-code.md now.")
        res = self.job("advance", JOB, "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("run: reviewer-code\n", res.stderr)
        self.assertNotIn("adversarial", res.stderr)
        self.write("round-2/review-code.md", PASS)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 2.", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "approve")
        self.assertEqual(self.job_state()["reviews"], {"code": "PASS", "spec": "PASS"})

    def test_deleting_branch_code_after_a_base_merge_names_every_routed_reviewer(self):
        self.round_two(code=PASS)
        self.base_commit({"other.py": "y = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"app.py": None, "README.md": "# Reworded\n"})
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def revert_before_base_merge(self, name):
        """Round 2 reverts round 1's reviewed change to name, then merges a base commit to name, and edits prose."""
        self.round_two(code=PASS)
        self.base_commit({name: "a = 1\nb = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({name: "a = 2\nb = 1\n"})  # round 1's reviewed change
        self.start_round_two()
        self.push({name: "a = 1\nb = 1\n"})  # round 2 reverts it
        self.base_commit({name: "a = 1\nb = 2\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"README.md": "# Reworded\n"})

    def test_reverting_reviewed_code_before_a_base_merge_names_every_routed_reviewer(self):
        self.revert_before_base_merge("core.py")
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_reverting_reviewed_code_in_a_non_ascii_file_before_a_base_merge_names_every_routed_reviewer(self):
        self.revert_before_base_merge("código.py")
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_a_prose_only_round_after_a_round_with_no_review_names_every_routed_reviewer(self):
        self.round_two(code=PASS)
        self.push({"app.py": "x = 2\n"})  # round 2's code, then the gate escalates: round 2 has no reviews
        self.write_job(**{**self.job_state(), "round": 3, "round_limit": 6, "round_head": self.head()})
        (self.d / "round-3").mkdir()
        self.push({"README.md": "# Reworded\n"})  # round 3, after the owner's feedback
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def undo_inside_base_merge(self, name, before, undo):
        """Round 2 undoes round 1's reviewed change to name inside its merge of a base commit that doesn't touch name,
        setting it to undo, or deleting it when undo is None, and edits prose."""
        self.round_two(code=PASS)
        if before is not None:
            self.base_commit({name: before})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({name: "reviewed = 2\n"})  # round 1's reviewed change
        self.start_round_two()
        self.base_commit({"other.py": "y = 1\n"})
        self.git("merge", "-q", "--no-commit", "--no-ff", "origin/main", cwd=self.wt)
        if undo is None:
            self.git("rm", "-q", name, cwd=self.wt)
        else:
            (self.wt / name).write_text(undo)
            self.git("add", name, cwd=self.wt)
        self.git("commit", "-q", "--no-edit", cwd=self.wt)
        self.push({"README.md": "# Reworded\n"})

    def test_reverting_reviewed_code_inside_a_base_merge_names_every_routed_reviewer(self):
        self.undo_inside_base_merge("core.py", "reviewed = 1\n", "reviewed = 1\n")
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_deleting_a_reviewed_file_inside_a_base_merge_names_every_routed_reviewer(self):
        self.undo_inside_base_merge("feature.py", None, None)
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_a_picked_reviewers_malformed_review_is_reported(self):
        self.round_two()
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.write("round-2/review-spec.md", PASS)
        self.write("round-2/review-code.md", "VERDICT: CHANGES\n\n## Findings\n1. fix it\n")
        self.assert_next("review", "reviewer-code", "reviewer-code: Rewrite round-2/review-code.md: finding 1 has "
                                                    "tag none, not [build] or [prose].")

    def resolver_round(self, resolution):
        """A gate in the round a resolver's merge of a conflict in app.py began, resolved as resolution."""
        self.round_two(code=PASS)
        head = self.head()
        self.base_commit({"app.py": "x = 'base'\n"})
        self.assertNotEqual(self.run_cmd(["git", "merge", "-q", "origin/main"], cwd=self.wt).returncode, 0)
        (self.wt / "app.py").write_text(resolution)
        self.git("add", "app.py", cwd=self.wt)
        self.git("commit", "-q", "--no-edit", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        merge = self.head()
        sc = {"base": self.git("rev-parse", "origin/main"), "head": head, "files": ["app.py"], "lines": 2,
              "small_lines": 20, "merge": merge, "round": 2}
        self.write_job(**{**self.job_state(), "round_head": merge, "small_conflict": sc})

    def test_a_resolver_round_that_settled_code_its_own_way_names_every_routed_reviewer(self):
        self.resolver_round("x = 'both'\n")
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_a_resolver_round_whose_gate_failed_first_names_every_routed_reviewer(self):
        self.resolver_round("x = 'both'\n")
        sc = self.job_state()["small_conflict"]
        self.write_job(**{**self.job_state(), "fix": {"head": sc["merge"], "passes": 1, "rerun": []}})
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_a_resolver_round_that_kept_the_branch_side_names_every_routed_reviewer(self):
        self.resolver_round("x = 1\n")
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_a_resolver_round_that_took_the_base_names_spec(self):
        self.resolver_round("x = 'base'\n")
        self.gate_passes("reviewer-spec", ["spec"])

    def test_the_round_after_a_resolver_round_is_not_measured_from_before_the_merge(self):
        self.resolver_round("x = 'both'\n")
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])
        for r in ("code", "spec"):
            self.write(f"round-2/review-{r}.md", PASS)
        self.write("round-2/review-adversarial.md",
                   "VERDICT: CHANGES\n\n## Caused by this change\n1. [prose] README.md reword it\n" + WHERE_I_RAN)
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")
        self.assertEqual(self.job_state()["round_head"], self.job_state()["small_conflict"]["merge"])
        self.write_job(**{**self.job_state(), "stage": "gate"})
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-spec, reviewer-adversarial", ["spec", "adversarial"])

    def test_a_push_during_review_goes_to_needs_human_not_approve(self):
        self.round_two()
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.write("round-2/review-code.md", PASS)
        self.write("round-2/review-spec.md", PASS)
        gated = self.head()
        self.push({"app.py": "x = 3\n"})  # code pushed during review
        res = self.job("advance", JOB, "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "review")
        self.assert_next("needs-human", "none", "none")
        self.assertIn(f"HEAD isn't the commit round 2's checks.md gated ({gated[:7]})",
                      (self.d / "decision-2.md").read_text())

    def pushed_during_review(self, spec):
        """A prose-only round 2 picks code and spec, both review the gated commit, and then code is pushed."""
        self.round_two()
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.write("round-2/review-code.md", PASS)
        self.write("round-2/review-spec.md", spec)
        self.push({"app.py": "x = 3\n"})  # code pushed during review, never gated

    def test_code_pushed_during_a_review_with_a_prose_finding_gets_every_reviewer_next_round(self):
        self.pushed_during_review("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")
        self.push({"README.md": "# Reworded again\n"})
        self.write_job(**{**self.job_state(), "stage": "gate"})
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_feedback_after_a_push_during_review_gets_every_reviewer(self):
        self.pushed_during_review(PASS)
        self.assert_next("needs-human", "none", "none")
        self.ok("feedback", JOB, stdin="Build it again.\n")
        self.write_job(**{**self.job_state(), "stage": "gate"})  # the builder commits nothing new
        self.gate_passes(EVERY, ["code", "spec", "adversarial"])

    def test_an_old_job_in_review_with_no_picked_set_needs_every_routed_reviewer(self):
        self.at("review", pr=5, agents=ROUTED, reviews={})
        self.checks("PASS")
        self.write("round-1/review-spec.md", PASS)
        self.assert_next("review", "reviewer-code, reviewer-adversarial",
                         "reviewer-code: Write round-1/review-code.md now. "
                         "reviewer-adversarial: Write round-1/review-adversarial.md now.")
        self.ok("sync", JOB)
        self.assertEqual(self.job_state()["reviews"], {"code": "pending", "spec": "PASS", "adversarial": "pending"})

    def test_a_review_from_a_reviewer_the_round_did_not_pick_is_ignored(self):
        self.round_two()
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.write("round-2/review-code.md", PASS)
        self.write("round-2/review-spec.md", PASS)
        self.write("round-2/review-adversarial.md", "VERDICT: CHANGES\n\n## Caused by this change\n1. [build] no\n")
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 2.")
        self.assertEqual(self.job_state()["reviews"], {"code": "PASS", "spec": "PASS"})


    def prose_feedback_round(self):
        """All-[prose] feedback on the parked round-1 job, then the prose-writer's READY, pushed round 2 and its
        move to gate."""
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("feedback", JOB, stdin="1. [prose] README.md: say dark mode is on.\n")
        self.assertEqual(self.job_state()["stage"], "prose")
        self.push({"README.md": "# Dark mode is on\n"})
        self.write("prose.md", "STATUS: READY\n\n# Prose\n\n## Log\n### Round 2\nDone.\n")
        self.ok("advance", JOB, "gate")

    def test_a_prose_feedback_round_after_passing_reviews_names_spec(self):
        self.at("approved", pr=5, agents=ROUTED, owners=PROSE_OWNERS)
        self.checks("PASS")
        for r in ("code", "spec", "adversarial"):
            self.review(r, PASS + WHERE_I_RAN)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.prose_feedback_round()
        self.gate_passes("reviewer-spec", ["spec"])

    def test_a_prose_feedback_round_after_a_missing_review_names_that_reviewer_again(self):
        agents = {"reviewers": {**ROUTED["reviewers"], "security": "sonnet"}}
        self.at("review", pr=5, agents=agents, owners=PROSE_OWNERS,
                reviews={r: "pending" for r in agents["reviewers"]})
        self.checks("PASS")
        for r in ("code", "spec", "adversarial"):
            self.review(r, PASS + WHERE_I_RAN)
        self.ok("advance", JOB, "needs-human")  # review-security.md is missing
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.prose_feedback_round()
        self.gate_passes("reviewer-spec, reviewer-security", ["spec", "security"])


class MutantPickTest(NextEnv):
    """A routed mutant runs only in a job with tests: a path in owners or the branch diff matches test_paths. In a
    later round it runs when no earlier round has a review-mutant.md, else by the rule the other reviewers follow."""

    def setUp(self):
        super().setUp()
        self.set_config(test_paths=["tests/*"])

    def gate_passes(self, run, reviews):
        """next at a passed gate names run, and advance sets job.reviews to reviews, all pending."""
        self.checks("PASS", self.job_state()["round"])
        self.assert_next("review", run, f"<header> Review round {self.job_state()['round']}.")
        self.assertEqual(self.job_state()["reviews"], {r: "pending" for r in reviews})

    def round_two(self, reviews, owners=TESTED_OWNERS):
        """A job in gate in round 2, its round starting at the worktree's HEAD, which round 1's gate passed, with
        these round-1 reviews, the reviewers round 1 picked."""
        self.at("gate", pr=5, round=2, agents=MUTANT_ROUTED, owners=owners, last_picked=list(reviews))
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.checks("PASS", 1)
        for r, text in reviews.items():
            self.write(f"round-1/review-{r}.md", text)

    def test_round_one_without_a_test_file_leaves_out_mutant(self):
        self.at("gate", pr=5, agents=MUTANT_ROUTED)
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.assertNotIn("mutant", self.job_state()["reviews"])

    def test_round_one_names_mutant_when_the_spec_lists_a_test_file(self):
        self.at("gate", pr=5, agents=MUTANT_ROUTED, owners=TESTED_OWNERS)
        self.gate_passes(EVERY_WITH_MUTANT, ["code", "spec", "mutant"])

    def test_round_one_names_mutant_when_only_the_diff_touches_a_test_file(self):
        self.at("gate", pr=5, agents=MUTANT_ROUTED)
        self.push({"tests/test_app.py": "assert True\n"})
        self.gate_passes(EVERY_WITH_MUTANT, ["code", "spec", "mutant"])

    def test_mutant_is_first_named_in_the_round_that_adds_the_first_test_file(self):
        self.round_two({"code": CODE_CHANGES, "spec": PASS}, owners=PROSE_OWNERS)
        self.push({"tests/test_app.py": "assert True\n"})
        self.gate_passes(EVERY_WITH_MUTANT, ["code", "spec", "mutant"])

    def test_a_prose_only_round_names_mutant_when_no_earlier_round_has_its_review(self):
        self.round_two({"code": PASS, "spec": PASS})  # round 1 ran before test_paths was set
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-spec, reviewer-mutant", ["spec", "mutant"])

    def test_a_later_code_change_names_mutant(self):
        self.round_two({"code": PASS, "spec": PASS, "mutant": MUTANT_PASS})
        self.push({"README.md": "# Reworded\n", "app.py": "x = 2\n"})
        self.gate_passes(EVERY_WITH_MUTANT, ["code", "spec", "mutant"])

    def test_a_prose_only_round_names_mutant_after_its_own_changes(self):
        self.round_two({"code": PASS, "spec": PASS, "mutant": MUTANT_CHANGES})
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-spec, reviewer-mutant", ["spec", "mutant"])

    def test_a_prose_only_round_leaves_out_mutant_after_it_passed(self):
        self.round_two({"code": PASS, "spec": PASS, "mutant": MUTANT_PASS})
        self.push({"README.md": "# Reworded\n"})
        self.gate_passes("reviewer-spec", ["spec"])

    def test_a_job_without_tests_goes_to_approve_with_no_mutant_review(self):
        self.at("gate", pr=5, agents=MUTANT_ROUTED)
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])
        self.write("round-1/review-code.md", PASS)
        self.write("round-1/review-spec.md", PASS)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "approve")
        self.assertFalse((self.d / "round-1" / "review-mutant.md").exists())

    def test_without_test_paths_mutant_is_never_named(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("test_paths")
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.at("gate", pr=5, agents=MUTANT_ROUTED, owners=TESTED_OWNERS)
        self.push({"tests/test_app.py": "assert True\n"})
        self.gate_passes("reviewer-code, reviewer-spec", ["code", "spec"])


if __name__ == "__main__":
    unittest.main()
