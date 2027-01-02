"""Tests of the build stage of `job next` and `job advance`."""

import os
import re
import shutil
import unittest

from tests.harness import BOOKKEEPING, SOURCE
from tests.stage_env import (ADVERSARIAL_PASS, BRANCH, GATE, JOB, NO_OWNERS, OWNERS, PR, PROSE_ONLY, PROSE_OWNERS, ROUTED,
                              WHERE_I_RAN, NextEnv, RouteEnv)

CLAIM = "## Equivalent claims\n1. Round 1, finding 1: no input tells `<` from `<=` here, in isolation.\n"
TICKED = "STATUS: READY\n\n# Build\n\n## Acceptance criteria\n1. [x] [build] app.py works: ran it\n\n"
NO_CHANGE = "## No change\n1. The limit is right: app.py already holds it.\n"
LOG = "\n## Log\n### Round 2\nChecked the limit.\n"
WITH_MUTANT = {"reviewers": {**ROUTED["reviewers"], "mutant": "sonnet"}}
MUTANT_CHANGES = "VERDICT: CHANGES\n\n## Findings\n1. [build] [SURVIVED] `<` to `<=` survives\n\n## Where I ran\n- Ran: mutmut\n"
CODE_CHANGES = "VERDICT: CHANGES\n\n## Findings\n1. [build] fix it\n"
BOOK_CHANGES = ("VERDICT: CHANGES\n\n## Findings\n1. [build] bookkeeping.md:3 says it is fast\n"
                "2. [build] the Changelog leaves out the flag:\n   add it to bookkeeping.md\n")
TWO_SURVIVORS = MUTANT_CHANGES.replace("\n\n## Where", "\n2. [build] [SURVIVED] `+` to `-` survives\n\n## Where")
MUTANT_REASONED = MUTANT_CHANGES.replace("[SURVIVED] `<` to `<=` survives", "[REASONED] no test pins the limit")


class BuildNextTest(NextEnv):
    """`job next` at the build stage."""

    def test_build_ready_to_prose_with_a_brief_add(self):
        self.at("build", owners={"prose": ["README.md"], "build": ["app.py"]})
        self.assertEqual(self.job("brief-add", JOB, "README.md", "a new flag").returncode, 0)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.", advance=False)
        self.assertFalse((self.d / "brief-add.md").exists())
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.")
        self.assertTrue((self.d / "brief-add.md").exists())

    def test_build_ready_to_gate(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_build_ready_with_an_unticked_criterion(self):
        self.at("build")
        self.write("spec.md", "# Spec\n\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")
        self.write("build.md", "STATUS: READY\n\n## Acceptance criteria\n1. [ ] [build] app.py works\n")
        self.assert_next("build", "builder", "build.md leaves the spec's [build] acceptance criteria 1 unticked: "
                                             "list each as `<n>. [x] [build] <criterion>: <evidence>` under "
                                             "`## Acceptance criteria`")

    def test_build_blocked(self):
        self.at("build")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_next("needs-human", "none", "none")

    def test_build_ready_without_owners(self):
        self.at("build")
        state = self.job_state()
        state.pop("owners")
        self.write_job(**state)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("build", "none", NO_OWNERS)

    def test_build_blocked_without_owners(self):
        self.at("build")
        self.drop_owners()
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_next("needs-human", "none", "none")

    def test_build_round_one_without_build_md(self):
        self.at("build")
        self.assert_next("build", "builder", "<header> Build round 1.")

    def marked(self):
        """The prompt's sentence on a conflict merge in app.py."""
        return (f" `job` merged {self.git('rev-parse', 'origin/main')[:7]} of origin/main and left conflict markers in "
                "app.py: resolve them by editing the files before the round's other work, and never run a merge.")

    def marked_base(self):
        """Commit a merge of a base that conflicts in app.py, with git's markers left in, as `job feedback` does."""
        self.base_commit({"app.py": "x = 'main'\n"})
        self.assertEqual(self.run_cmd(["git", "merge", "--no-edit", "origin/main"], cwd=self.wt).returncode, 1)
        self.commit(self.wt, {})

    def test_files_with_markers_are_named_in_round_one_but_not_in_a_fix_pass(self):
        self.at("build")
        self.marked_base()
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.assert_next("build", "builder", "<header> Build round 1." + self.marked())
        self.write_job(**{**self.job_state(), "fix": {"head": self.head(), "passes": 1, "rerun": []}})
        prompt = self.job("next", JOB).stdout
        self.assertIn("fix pass 1", prompt)
        self.assertNotIn("conflict markers", prompt)

    def test_a_base_that_conflicts_but_is_not_merged_is_not_named(self):
        self.at("build")
        self.base_commit({"app.py": "x = 'main'\n"})
        self.assert_next("build", "builder", "<header> Build round 1.")

    def test_a_git_that_cannot_try_the_merge_is_an_error_and_not_a_conflict(self):
        self.at("build")
        self.marked_base()
        fake = self.tmp / "fakebin" / "git"
        fake.write_text('#!/bin/sh\nif [ "$1" = merge-tree ]; then echo "usage: git merge-tree" >&2; exit 129; fi\n'
                        f'exec "{shutil.which("git")}" "$@"\n')
        fake.chmod(0o755)
        self.assert_fails("git merge-tree failed (it needs git 2.38 or newer): usage: git merge-tree")

    def test_files_with_markers_are_named_after_review_changes_too(self):
        self.changes(1)
        self.marked_base()
        self.assertIn("update build.md for round 2." + self.marked(), self.job("next", JOB).stdout)

    def test_build_round_one_with_no_commit(self):
        self.at("build")
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("build", "builder", "<header> Build round 1.")

    def no_commit(self, stage, **fields):
        """A job in stage whose worktree has no commit on the base and whose branch was never pushed."""
        self.wt = self.make_worktree(JOB, BRANCH)
        self.write_job(stage=stage, branch=BRANCH, round=1, worktree=str(self.wt), agents=ROUTED,
                       round_head=self.git("rev-parse", "origin/main"), **fields)
        self.write_records()
        (self.d / "round-1").mkdir()

    def test_a_prose_only_build_with_no_commit_goes_to_prose_without_a_pr(self):
        self.no_commit("build", owners=PROSE_ONLY)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.")
        self.assertEqual((self.job_state()["pr"], self.job_state()["pr_url"]), (None, None))

    def test_a_build_with_malformed_owners_and_no_commit_is_refused(self):
        self.no_commit("build", owners={"prose": []})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_fails("job.json has a malformed owners")
        self.assertNotIn("Traceback", self.job("next", JOB).stderr)

    def test_a_build_with_files_and_no_commit_runs_the_builder(self):
        self.no_commit("build", owners=OWNERS)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("build", "builder", "<header> Build round 1.")

    def prose_only_round_two(self, pr=5):
        """A prose-only job whose round 1 went through prose with PR pr, back in build after a [build] finding,
        its READY build.md from round 1 older than the reviews."""
        prose = {"head": self.git("rev-parse", "origin/main"), "files": ["README.md"], "mode": "brief", "round": 1,
                 "briefed": 0}
        self.no_commit("review", owners=PROSE_ONLY, pr=pr, pr_url=pr and PR["url"], prose=prose)
        self.push({"README.md": "# Dark mode\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        os.utime(self.d / "build.md", (0, 0))
        self.write("round-1/review-code.md", CODE_CHANGES)
        self.write("round-1/review-adversarial.md", ADVERSARIAL_PASS)
        self.ok("advance", JOB, "build")

    def test_a_prose_only_round_two_with_only_build_findings_goes_to_the_gate_with_its_pr(self):
        self.prose_only_round_two()
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")
        self.assertEqual((self.job_state()["pr"], self.job_state()["pr_url"]), (5, PR["url"]))

    def test_a_prose_only_round_two_with_no_commit_and_no_pr_skips_the_pr_check(self):
        self.prose_only_round_two(pr=None)
        self.fixtures["pr_list"] = []
        self.save_fixtures()
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")
        self.assertEqual(self.job_state()["pr"], None)

    def test_a_prose_only_build_that_commits_records_its_open_pr(self):
        self.no_commit("build", owners=PROSE_ONLY)
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.")
        self.assertEqual((self.job_state()["pr"], self.job_state()["pr_url"]), (PR["number"], PR["url"]))

    def test_a_prose_only_round_two_with_round_ones_build_md_runs_the_builder(self):
        self.prose_only_round_two()
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)
        self.assertEqual(self.job_state()["stage"], "build")

    def test_a_prose_only_round_two_with_an_unpushed_commit_runs_the_builder(self):
        self.prose_only_round_two()
        self.commit(self.wt, {"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("build", "builder", f"{BRANCH} isn't pushed: local {self.head()[:7]}, origin "
                                             f"{self.git('rev-parse', 'origin/' + BRANCH, cwd=self.wt)[:7]}")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.assert_next("gate", GATE, "none")
        self.assertEqual(self.job_state()["pr"], 5)

    def mutant_reviews(self, n, code="VERDICT: PASS\n", mutant=MUTANT_CHANGES):
        """Round n's reviews, the mutant's at CHANGES unless told otherwise, written in its review stage."""
        self.write(f"round-{n}/review-mutant.md", mutant)
        self.write(f"round-{n}/review-code.md", code)
        self.write(f"round-{n}/review-adversarial.md", ADVERSARIAL_PASS)

    def after_mutant_review(self, code="VERDICT: PASS\n", mutant=MUTANT_CHANGES, agents=WITH_MUTANT, **extra):
        """Round 2 of build with no commit yet, after round 1's reviews; extra names more review files."""
        self.at("review", pr=5, agents=agents)
        self.mutant_reviews(1, code, mutant)
        for name, text in extra.items():
            self.write(f"round-1/review-{name}.md", text)
        self.ok("advance", JOB, "build")

    def test_build_answered_only_by_an_equivalent_claim_goes_to_the_gate(self):
        self.after_mutant_review()
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_build_answered_only_by_an_equivalent_claim_with_a_push_from_elsewhere_runs_the_builder(self):
        self.after_mutant_review()
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        other = self.tmp / "other"
        self.git("clone", "-q", "--branch", BRANCH, str(self.origin), str(other), cwd=self.tmp)
        self.commit(other, {"app.py": "x = 3\n"})
        self.git("push", "-q", "origin", BRANCH, cwd=other)
        remote = self.git("rev-parse", "HEAD", cwd=other)
        self.assert_next("build", "builder", f"{BRANCH} isn't pushed: local {self.head()[:7]}, origin {remote[:7]}")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)

    def test_build_with_no_commit_and_an_empty_equivalent_claims_section_runs_the_builder(self):
        self.after_mutant_review()
        self.write("build.md", "STATUS: READY\n\n# Build\n\n## Equivalent claims\n\n## Log\n")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_from_an_earlier_round_runs_the_builder(self):
        self.at("review", pr=5, agents=WITH_MUTANT)
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        os.utime(self.d / "build.md", (0, 0))  # written before round 1's reviews
        self.mutant_reviews(1)
        self.ok("advance", JOB, "build")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_only_none_under_equivalent_claims_runs_the_builder(self):
        self.after_mutant_review()
        self.write("build.md", "STATUS: READY\n\n# Build\n\n## Equivalent claims\nNone.\n\n## Log\n")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_when_the_code_review_asked_too_runs_the_builder(self):
        self.after_mutant_review(code=CODE_CHANGES)
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_when_another_review_has_no_verdict_runs_the_builder(self):
        self.after_mutant_review()
        self.write("round-1/review-code.md", "Looked at it.\n")  # the review stage itself never passes this
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_when_only_another_review_asked_runs_the_builder(self):
        self.after_mutant_review(code=CODE_CHANGES, mutant="VERDICT: PASS\n\n## Where I ran\n- Ran: mutmut\n")
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_when_every_other_review_passed_goes_to_the_gate(self):
        agents = {"reviewers": {**WITH_MUTANT["reviewers"], "spec": "sonnet"}}
        self.after_mutant_review(agents=agents, spec="VERDICT: PASS\n")
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_build_with_no_commit_and_a_claim_when_verdicts_have_the_spacing_reviews_allow_goes_to_the_gate(self):
        self.after_mutant_review(code="VERDICT:PASS\n", mutant=MUTANT_CHANGES.replace("VERDICT: ", "VERDICT:  ", 1))
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_build_with_no_commit_and_a_claim_right_after_feedback_runs_the_builder(self):
        self.at("needs-human", pr=5, agents=WITH_MUTANT)
        self.mutant_reviews(1)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Ship it as is.\n")
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("build", "builder", "<header> Build round 2. The user gave feedback: read feedback-1.md "
                                             "and address it, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_two_rounds_after_feedback_goes_to_the_gate(self):
        self.at("needs-human", pr=5, agents=WITH_MUTANT)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Rename it.\n")
        self.write_job(**{**self.job_state(), "stage": "review"})
        self.mutant_reviews(2)
        self.ok("advance", JOB, "build")
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def after_feedback(self, build_md, before=None, **job):
        """Round 2 of build with no commit, begun by feedback, with this build.md; before is one older than it."""
        self.at("needs-human", pr=5, **job)
        self.write("spec.md", "# Spec\n\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        if before:
            self.write("build.md", before)
        self.ok("feedback", JOB, stdin="1. Is the limit right? Check it.\n")
        if build_md:
            self.write("build.md", build_md)

    def assert_feedback_prompt_again(self):
        self.assert_next("build", "builder", "<header> Build round 2. The user gave feedback: read feedback-1.md "
                                             "and address it, push, and update build.md for round 2.")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)

    def test_a_feedback_round_with_a_no_change_reason_goes_to_the_gate(self):
        self.after_feedback(TICKED + NO_CHANGE + LOG)
        self.assert_next("gate", GATE, "none")

    def test_a_no_change_round_with_no_log_entry_for_it_is_refused(self):
        self.after_feedback(None)
        for name, log in {"no log": "", "older entry": "\n## Log\n### Round 1\nBuilt it.\n",
                          "later number": LOG.replace("Round 2", "Round 20"),
                          "entry outside the log": "\n### Round 2\nChecked it.\n\n## Log\n### Round 1\nBuilt it.\n",
                          "fenced entry": f"\n## Log\n```{LOG}```\n"}.items():
            with self.subTest(name):
                self.write("build.md", TICKED + NO_CHANGE + log)
                missing = "build.md has no `### Round 2` under `## Log`: the builder must rewrite build.md for this round"
                self.assert_next("build", "builder", missing)
                refused = self.job("advance", JOB, "gate")
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn(missing, refused.stderr)

    def test_a_no_change_round_whose_log_starts_with_an_earlier_round_goes_to_the_gate(self):
        self.after_feedback(TICKED + NO_CHANGE + "\n## Log\n### Round 1\nBuilt it.\n\n### Round 2\nChecked the limit.\n")
        self.assert_next("gate", GATE, "none")

    def test_a_prose_only_feedback_round_with_no_log_entry_is_refused(self):
        self.after_feedback(TICKED, owners=PROSE_ONLY)
        missing = "build.md has no `### Round 2` under `## Log`: the builder must rewrite build.md for this round"
        self.assert_next("build", "builder", missing)
        refused = self.job("advance", JOB, "prose")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn(missing, refused.stderr)

    def test_a_feedback_round_with_a_commit_needs_no_log_entry(self):
        self.after_feedback(TICKED)
        self.push({"app.py": "x = 2\n"})
        self.assert_next("gate", GATE, "none")

    def test_a_no_change_reason_that_starts_with_none_goes_to_the_gate(self):
        self.after_feedback(TICKED + "## No change\nNone of the items needs code: the limit is right.\n" + LOG)
        self.assert_next("gate", GATE, "none")

    def test_a_no_change_reason_beside_a_fence_goes_to_the_gate(self):
        self.after_feedback(TICKED + "## No change\n```\n## Log\n```\n1. The limit is right.\n" + LOG)
        self.assert_next("gate", GATE, "none")

    def test_a_feedback_round_with_no_commit_and_no_no_change_section_runs_the_builder(self):
        self.after_feedback(TICKED)
        self.assert_feedback_prompt_again()

    def test_a_feedback_round_with_an_empty_no_change_section_runs_the_builder(self):
        self.after_feedback(TICKED + "## No change\n\n## Log\n### Round 2\nChecked the limit.\n")
        self.assert_feedback_prompt_again()

    def test_a_feedback_round_with_only_none_under_no_change_runs_the_builder(self):
        self.after_feedback(None)
        for none in ("None.", "none", "NONE."):
            with self.subTest(none=none):
                self.write("build.md", f"{TICKED}## No change\n{none}\n\n## Log\n### Round 2\nChecked the limit.\n")
                self.assert_feedback_prompt_again()

    def test_a_feedback_round_with_only_fenced_text_under_no_change_runs_the_builder(self):
        self.after_feedback(TICKED + "## No change\n```\n1. The limit is right.\n```\n")
        self.assert_feedback_prompt_again()

    def test_a_feedback_round_with_the_no_change_heading_in_a_fence_runs_the_builder(self):
        self.after_feedback(f"{TICKED}```\n{NO_CHANGE}```\n")
        self.assert_feedback_prompt_again()

    def test_a_no_change_section_in_a_build_md_that_is_not_ready_runs_the_builder(self):
        self.after_feedback((TICKED + NO_CHANGE).replace("STATUS: READY\n\n", ""))
        self.assert_feedback_prompt_again()

    def test_a_no_change_reason_after_a_changes_review_and_feedback_goes_to_the_gate(self):
        self.changes(1)
        self.write_job(**{**self.job_state(), "stage": "needs-human"})
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Leave it as it is.\n")
        self.write("build.md", TICKED + NO_CHANGE + LOG)
        self.assert_next("gate", GATE, "none")

    def test_a_no_change_section_from_before_the_feedback_runs_the_builder(self):
        self.after_feedback(None, before=TICKED + NO_CHANGE)
        self.assert_feedback_prompt_again()

    def test_a_no_change_section_in_a_blocked_build_goes_to_the_owner(self):
        self.after_feedback((TICKED + NO_CHANGE).replace("READY", "BLOCKED"))
        self.assert_next("needs-human", "none", "none")

    def test_a_no_change_section_in_a_round_begun_by_a_review_runs_the_builder(self):
        self.changes(1)
        self.ok("advance", JOB, "build")
        self.write("build.md", TICKED + NO_CHANGE)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)

    def test_a_no_change_round_with_an_unticked_criterion_is_refused(self):
        self.after_feedback(TICKED.replace("[x]", "[ ]") + NO_CHANGE)
        self.assert_next("build", "builder", "build.md leaves the spec's [build] acceptance criteria 1 unticked: list "
                                             "each as `<n>. [x] [build] <criterion>: <evidence>` under "
                                             "`## Acceptance criteria`")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)

    def test_build_with_no_commit_and_one_claim_for_two_survivors_runs_the_builder(self):
        self.after_mutant_review(mutant=TWO_SURVIVORS)
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_a_claim_for_each_of_two_survivors_goes_to_the_gate(self):
        self.after_mutant_review(mutant=TWO_SURVIVORS)
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}2. Round 1, finding 2: same on zero.\n")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_build_with_no_commit_and_a_claim_for_a_reasoned_finding_runs_the_builder(self):
        self.after_mutant_review(mutant=MUTANT_REASONED)
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_with_no_commit_and_only_a_fenced_claim_runs_the_builder(self):
        self.after_mutant_review()
        self.write("build.md", "STATUS: READY\n\n# Build\n\n## Equivalent claims\n```\n1. Round 1, finding 1\n```\n")
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def after_bookkeeping_review(self, code=BOOK_CHANGES, mutant="VERDICT: PASS\n\n## Where I ran\n- Ran: mutmut\n",
                                 spec="VERDICT: PASS\n", adversarial=ADVERSARIAL_PASS, claims="", rewrite=True):
        """Round 2 of build with no commit, after every reviewer wrote round 1's reviews on a gated commit, with a
        READY build.md and, unless rewrite is off, a rewritten bookkeeping.md."""
        self.set_config(prose_paths=["README.md"], test_paths=["test_*"])
        self.at("gate", pr=5, agents={"reviewers": {"spec": "sonnet", **WITH_MUTANT["reviewers"]}},
                owners={"prose": [], "build": ["app.py", "test_app.py"]})
        self.checks("PASS")
        self.ok("advance", JOB, "review")
        for name, text in {"code": code, "mutant": mutant, "spec": spec, "adversarial": adversarial}.items():
            self.review(name, text)
        self.ok("advance", JOB, "build")
        if rewrite:
            self.write("bookkeeping.md", BOOKKEEPING.replace("Built.", "Built, with a flag."))
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{claims}")

    def assert_gate_then(self, reviewers):
        """The round leaves for the gate, and after a PASS exactly these reviewers run."""
        self.assert_next("gate", GATE, "none")
        self.checks("PASS", 2)
        self.assert_next("review", reviewers, "<header> Review round 2.")

    def assert_review_prompt_again(self):
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")
        self.assertNotEqual(self.job("advance", JOB, "gate").returncode, 0)
        self.assertEqual(self.job_state()["stage"], "build")

    def test_a_round_that_only_corrects_bookkeeping_goes_to_the_gate_then_to_spec_and_code(self):
        self.after_bookkeeping_review()
        self.assert_gate_then("reviewer-spec, reviewer-code")

    def test_a_corrected_bookkeeping_beside_an_equivalent_claim_goes_to_the_gate_then_to_the_mutant_reviewer_too(self):
        self.after_bookkeeping_review(mutant=MUTANT_CHANGES, claims=CLAIM)
        self.assert_gate_then("reviewer-spec, reviewer-code, reviewer-mutant")

    def test_a_bookkeeping_finding_with_the_file_not_rewritten_runs_the_builder(self):
        self.after_bookkeeping_review(rewrite=False)
        self.assert_review_prompt_again()

    def test_a_rewritten_bookkeeping_with_round_ones_build_md_runs_the_builder(self):
        self.after_bookkeeping_review()
        os.utime(self.d / "build.md", (0, 0))
        self.assert_review_prompt_again()

    def test_a_code_finding_that_does_not_name_bookkeeping_runs_the_builder(self):
        self.after_bookkeeping_review(code=BOOK_CHANGES + "3. [build] app.py:1 is wrong\n")
        self.assert_review_prompt_again()

    def test_a_code_review_whose_findings_cannot_be_read_runs_the_builder(self):
        self.after_bookkeeping_review()
        self.review("code", "VERDICT: CHANGES\n\nbookkeeping.md is wrong\n")  # the review stage itself never passes this
        self.write("bookkeeping.md", BOOKKEEPING)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_review_prompt_again()

    def test_a_corrected_bookkeeping_with_an_unanswered_mutant_finding_runs_the_builder(self):
        self.after_bookkeeping_review(mutant=TWO_SURVIVORS, claims=CLAIM)
        self.assert_review_prompt_again()

    def test_a_corrected_bookkeeping_when_the_adversarial_review_asked_too_runs_the_builder(self):
        self.after_bookkeeping_review(
            adversarial=BOOK_CHANGES.replace("## Findings", "## Caused by this change") + WHERE_I_RAN)
        self.assert_review_prompt_again()

    def test_a_corrected_bookkeeping_when_the_spec_review_asked_too_runs_the_builder(self):
        self.after_bookkeeping_review(spec=BOOK_CHANGES)
        self.assert_review_prompt_again()

    def test_an_equivalent_claim_does_not_answer_the_adversarial_review(self):
        self.after_bookkeeping_review(
            mutant=MUTANT_CHANGES, claims=CLAIM, adversarial="VERDICT: CHANGES\n\n## Caused by this change\n"
                                                             "1. [build] app.py:1 crashes on an empty file\n" + WHERE_I_RAN)
        self.assert_review_prompt_again()

    def test_a_code_finding_about_bookkeeping_that_does_not_name_the_file_runs_the_builder(self):
        self.after_bookkeeping_review(
            code="VERDICT: CHANGES\n\n## Findings\n1. [build] build.py:107 the bookkeeping check crashes on a folder\n")
        self.assert_review_prompt_again()

    def test_a_claim_for_each_of_a_survivor_and_a_reasoned_finding_runs_the_builder(self):
        self.after_mutant_review(mutant=TWO_SURVIVORS.replace("2. [build] [SURVIVED]", "2. [build] [REASONED]"))
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}2. Round 1, finding 2: same on zero.\n")
        self.assert_review_prompt_again()

    def test_a_claim_more_than_the_mutant_findings_goes_to_the_gate(self):
        self.after_mutant_review()
        self.write("build.md", f"STATUS: READY\n\n# Build\n\n{CLAIM}2. An earlier round's finding: same on zero.\n")
        self.assert_next("gate", GATE, "none")

    def test_a_corrected_bookkeeping_when_another_review_has_no_verdict_runs_the_builder(self):
        self.after_bookkeeping_review()
        self.review("spec", "Looked at it.\n")  # the review stage itself never passes this
        self.write("bookkeeping.md", BOOKKEEPING)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_review_prompt_again()

    def test_a_round_with_no_commit_when_no_review_asked_for_changes_runs_the_builder(self):
        self.at("build", pr=5, round=2)
        self.review("code", "VERDICT: PASS\n")
        self.review("adversarial", ADVERSARIAL_PASS)
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("build", "builder", "<header> Build round 2.")

    def test_a_mutant_review_with_no_finding_and_no_claim_runs_the_builder(self):
        self.after_mutant_review()
        self.review("mutant", "VERDICT: CHANGES\n\n## Findings\nNone.\n")  # the review stage itself never passes this
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_review_prompt_again()

    def test_a_corrected_bookkeeping_in_a_feedback_round_with_no_no_change_section_runs_the_builder(self):
        self.at("review", pr=5)
        self.review("code", BOOK_CHANGES)
        self.review("adversarial", ADVERSARIAL_PASS)
        self.write_job(**{**self.job_state(), "stage": "needs-human"})
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Correct the devlog.\n")
        self.write("bookkeeping.md", BOOKKEEPING)
        self.write("build.md", TICKED + LOG)
        self.assert_feedback_prompt_again()

    def test_build_fix_round_after_review_changes_runs_the_builder(self):
        self.changes(1)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertEqual(self.job("advance", JOB, "build").returncode, 0)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")
        self.push({"app.py": "x = 2\n"})
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_build_fix_round_after_a_changes_review_with_the_spacing_reviews_allow_runs_the_builder(self):
        self.changes(1)
        self.write("round-1/review-code.md", "VERDICT:  CHANGES\n\n## Findings\n1. [build] fix it\n")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertEqual(self.job("advance", JOB, "build").returncode, 0)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_build_fix_pass_after_a_gate_failure_runs_the_builder(self):
        self.at("gate", pr=5)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.checks("FAIL")
        self.assertEqual(self.job("advance", JOB, "build").returncode, 0)
        self.assertEqual(self.job_state()["round"], 1)
        self.assert_next("build", "builder", "<header> Build round 1, fix pass 1. The gate failed: read round-1/checks.md "
                                             "and checks.log, fix it, push, and update build.md. It is yours because of the files changed "
                                             f"since the merge base {self.git('rev-parse', 'origin/main')[:7]}.")

    def test_build_fix_round_after_feedback_runs_the_builder(self):
        self.at("needs-human", pr=5)
        self.checks("FAIL")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        res = self.job("feedback", JOB, stdin="Rename it.\n")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_next("build", "builder", "<header> Build round 2. The user gave feedback: read feedback-1.md "
                                             "and address it, push, and update build.md for round 2. The gate failed on "
                                             "the commit this round began at: read round-1/checks.md and checks.log, "
                                             "and fix what is yours to fix.")

    def test_feedback_on_a_blocked_build_runs_the_builder(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB, "needs-human")
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.assert_next("build", "builder", "<header> Build round 2. The user gave feedback: read feedback-1.md "
                                             "and address it, push, and update build.md for round 2.")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstill stuck\n")
        self.assert_next("needs-human", "none", "none")

    def test_build_with_a_push_from_elsewhere(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        other = self.tmp / "other"
        self.git("clone", "-q", "--branch", BRANCH, str(self.origin), str(other), cwd=self.tmp)
        self.commit(other, {"app.py": "x = 3\n"})
        self.git("push", "-q", "origin", BRANCH, cwd=other)
        remote = self.git("rev-parse", "HEAD", cwd=other)
        self.assert_next("build", "builder", f"{BRANCH} isn't pushed: local {self.head()[:7]}, origin {remote[:7]}")

    def test_build_whose_base_merge_keeps_the_base_prose_leaves_build(self):
        self.at("build", owners=PROSE_OWNERS)
        self.base_commit({"README.md": "# One\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"README.md": "# Two\n"})  # the branch's change, from before the round
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.base_commit({"README.md": "# Three\n"})
        self.git("merge", "-q", "--no-edit", "-X", "theirs", "origin/main", cwd=self.wt)  # keeps the base's version
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.write_job(**{**self.job_state(), "round_head": self.head()})  # sync-base's merge starts the round
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        res = self.job("advance", JOB)
        self.assertNotIn("change prose files", res.stderr)
        self.assertNotEqual(self.job_state()["stage"], "build", res.stderr)

    def at_round_two(self, **fields):
        """A build job in round 2 with no commit yet this round, and a READY build.md."""
        self.at("build", pr=5, round=2, **fields)
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.write("build.md", "STATUS: READY\n\n# Build\n")

    def assert_base_refused(self, found):
        """next sends the builder back with found and the way out, and advance takes no other stage."""
        lines = self.job("next", JOB).stdout.splitlines()
        self.assertEqual(lines[:2], ["stage: build", "run: builder"])
        way_out = ("only `job` merges main, when a round from the owner's feedback or a conflict round starts, and the "
                   "builder never does. Undo it if it isn't pushed yet. If it is pushed, never force-push: write `STATUS: BLOCKED`")
        for text in (found, way_out):
            self.assertIn(text, lines[2])
        for text in ("isn't pushed:", "prose files", "sync-base"):
            self.assertNotIn(text, lines[2])
        for stage in ("gate", "prose"):
            self.assertNotEqual(self.job("advance", JOB, stage).returncode, 0)
        self.assertEqual(self.job_state()["stage"], "build")

    def test_a_builders_merge_of_the_base_is_refused(self):
        self.at_round_two()
        self.base_commit({"README.md": "# base\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({"app.py": "x = 2\n"})
        self.assert_base_refused(f"brought in {self.git('rev-parse', 'origin/main')[:7]}, a commit of origin/main")

    def test_a_builders_merge_of_a_base_that_conflicts_is_refused(self):
        self.at_round_two()
        self.base_commit({"other.py": "y = 1\n"})
        self.base_commit({"app.py": "x = 'main'\n"})
        self.assertEqual(self.run_cmd(["git", "merge", "origin/main"], cwd=self.wt).returncode, 1)
        self.push({"app.py": "x = 'both'\n"})
        self.assert_base_refused(f"brought in {self.git('rev-parse', 'origin/main')[:7]}, a commit of origin/main")

    def test_a_builders_second_merge_in_a_round_on_a_conflict_merge_is_refused(self):
        self.at("build", pr=5)
        self.base_commit({"app.py": "x = 'main'\n"})
        self.on_conflict_merge()
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.push({"app.py": "x = 'both'\n"})
        self.base_commit({"other.py": "y = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.assert_base_refused(f"brought in {self.git('rev-parse', 'origin/main')[:7]}, a commit of origin/main")

    def test_a_fast_forward_to_the_base_is_refused(self):
        self.at_round_two()
        self.git("push", "-q", "origin", "HEAD:main", cwd=self.wt)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.base_commit({"other.py": "y = 1\n"})
        self.git("merge", "-q", "--ff-only", "origin/main", cwd=self.wt)
        self.assert_base_refused(f"brought in {self.head()[:7]}, a commit of origin/main")

    def assert_markers_left(self, *names):
        """next sends the builder back with these files, and advance takes no other stage."""
        lines = self.job("next", JOB).stdout.splitlines()
        self.assertEqual(lines[:2], ["stage: build", "run: builder"])
        self.assertIn(f"conflict markers are left in {', '.join(names)}: resolve them by editing the files", lines[2])
        self.assertIn(f"The merged base is {self.merged_base}", lines[2])
        for stage in ("gate", "prose"):
            self.assertNotEqual(self.job("advance", JOB, stage).returncode, 0)
        self.assertEqual(self.job_state()["stage"], "build")

    def conflict_round(self, ours, theirs, **fields):
        """Round 2 on the conflict merge of a branch that changed ours and a base that changed theirs, with a READY
        build.md."""
        self.at("build", pr=5, **fields)
        self.push(ours)
        self.base_commit(theirs)
        self.on_conflict_merge()
        self.write("build.md", "STATUS: READY\n\n# Build\n")

    def test_a_round_stays_in_build_until_every_conflicted_file_is_resolved(self):
        self.conflict_round({"app.py": "x = 2\n", "lib.py": "a = 2\n"}, {"app.py": "x = 3\n", "lib.py": "a = 3\n"})
        self.push({"other.py": "y = 1\n"})
        self.assert_markers_left("app.py", "lib.py")
        self.push({"app.py": "x = 5\n"})
        self.assert_markers_left("lib.py")
        self.push({"lib.py": None})
        self.assert_next("gate", GATE, "none")

    def test_one_marker_left_of_either_kind_keeps_the_round_in_build(self):
        self.conflict_round({"app.py": "x = 2\n"}, {"app.py": "x = 3\n"})
        for left in ("<<<<<<< HEAD\nx = 5\n", "x = 5\n>>>>>>> origin/main\n", "x = 5\n>>>>>>> origin/main"):
            with self.subTest(left):
                self.push({"app.py": left})
                self.assert_markers_left("app.py")

    def test_the_prompt_and_the_refusal_name_the_merged_base_after_the_base_moved_on(self):
        self.at("build", pr=5)
        self.push({"app.py": "x = 2\n"})
        self.base_commit({"app.py": "x = 3\n"})
        self.on_conflict_merge()
        merged = self.git("rev-parse", "HEAD^2", cwd=self.wt)[:7]
        self.base_commit({"other.py": "y = 1\n"})
        self.assertIn(f"`job` merged {merged} of origin/main and left conflict markers", self.job("next", JOB).stdout)
        self.push({"mine.py": "m = 1\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_markers_left("app.py")
        self.assertEqual(self.merged_base, merged)

    def test_lines_that_only_look_like_a_marker_leave_build(self):
        self.conflict_round({"app.py": "x = 2\n"}, {"app.py": "x = 3\n"})
        self.push({"app.py": "Title\n=======\n <<<<<<< HEAD\n<<<<<<< HEADER\n>>>>>>> origin/main2\n"})
        self.assert_next("gate", GATE, "none")

    def test_a_marker_in_a_file_that_did_not_conflict_keeps_the_round_in_build(self):
        self.conflict_round({"app.py": "x = 2\n"}, {"app.py": "x = 3\n"})
        self.push({"app.py": "x = 5\n", "notes.md": "An example:\n<<<<<<< HEAD\n"})
        self.assert_markers_left("notes.md")
        self.push({"notes.md": "An example:\n"})
        self.assert_next("gate", GATE, "none")

    def test_a_marker_on_a_branch_whose_merge_of_the_base_was_clean_leaves_build(self):
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.base_commit({"other.py": "y = 1\n"})
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.git("rev-parse", "HEAD^2", cwd=self.wt), self.git("rev-parse", "origin/main"))
        self.push({"notes.md": "An example:\n<<<<<<< HEAD\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_marker_in_a_file_only_the_base_has_changed_leaves_build(self):
        self.conflict_round({"app.py": "x = 2\n"}, {"app.py": "x = 3\n", "guide.md": "An example:\n<<<<<<< HEAD\n"})
        self.push({"app.py": "x = 5\n"})
        self.assert_next("gate", GATE, "none", advance=False)
        self.base_commit({"guide.md": "An example:\n"})
        self.assertIn("<<<<<<< HEAD\n", (self.wt / "guide.md").read_text())
        self.assert_next("gate", GATE, "none")

    def test_markers_in_a_file_the_base_then_renamed_keep_the_round_in_build(self):
        self.base_renames_a_marked_file("old.py", "new.py")
        self.push({"other.py": "y = 1\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_markers_left("new.py")
        self.push({"new.py": "ours = 1\n"})
        self.assert_next("gate", GATE, "none")

    def test_markers_in_a_file_the_builder_renamed_keep_the_round_in_build(self):
        self.conflict_round({"app.py": "x = 2\n"}, {"app.py": "x = 3\n"})
        self.push({"app.py": None, "moved.py": (self.wt / "app.py").read_text()})
        self.assert_markers_left("moved.py")
        self.push({"moved.py": "x = 5\n"})
        self.assert_next("gate", GATE, "none")

    def test_markers_with_crlf_line_ends_in_another_encoding_keep_the_round_in_build(self):
        def write(tree, last):
            (tree / "old.py").write_bytes(b"caf\xe9\r\n" + last + b"\r\n")
        seed = self.make_worktree("seed", "test/seed")
        write(seed, b"x = 1")
        self.commit(seed, {})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.at("build", pr=5)
        write(self.wt, b"x = 2")
        self.push({})
        write(seed, b"x = 3")
        self.base_commit({})
        self.on_conflict_merge()
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertIn(b"<<<<<<< HEAD\r\n", (self.wt / "old.py").read_bytes())
        self.push({"other.py": "y = 1\n"})
        self.assert_markers_left("old.py")
        write(self.wt, b"x = 5")
        self.push({})
        self.assert_next("gate", GATE, "none")

    def test_markers_in_a_file_the_branch_renamed_keep_the_round_in_build(self):
        lines = [f"line {i}\n" for i in range(12)]
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"old.py": "".join(lines)})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.conflict_round({"old.py": None, "new.py": "".join(["ours\n", *lines[1:]])},
                            {"old.py": "".join(["base\n", *lines[1:]])})
        text = (self.wt / "new.py").read_text()
        self.assertIn("<<<<<<< HEAD:new.py\n", text)
        self.assertIn(">>>>>>> origin/main:old.py\n", text)
        self.push({"other.py": "y = 1\n"})
        self.assert_markers_left("new.py")
        self.push({"new.py": "".join(["both\n", *lines[1:]])})
        self.assert_next("gate", GATE, "none")

    def test_markers_from_a_merge_of_another_branch_are_not_the_bases(self):
        self.at("build", pr=5)
        self.git("checkout", "-q", "-b", "side", "origin/main", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 'side'\n"})
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.assertEqual(self.run_cmd(["git", "merge", "side"], cwd=self.wt).returncode, 1)
        self.push({})
        self.assertIn("<<<<<<< HEAD\n", (self.wt / "app.py").read_text())
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_merge_of_the_base_and_another_branch_at_once_has_no_markers(self):
        self.at("build", pr=5)
        self.base_commit({"other.py": "y = 1\n"})
        self.git("branch", "-q", "side", cwd=self.wt)
        self.git("checkout", "-q", "side", cwd=self.wt)
        self.commit(self.wt, {"side.py": "z = 1\n"})
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.commit(self.wt, {"mine.py": "m = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", "side", cwd=self.wt)
        self.assertEqual(len(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=self.wt).split()), 4)
        self.push({"app.py": "x = 2\n"})
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.assert_next("build", "builder", "<header> Build round 1.")

    def conflict_in_prose(self):
        """Round 2 on a conflict merge in README.md."""
        self.conflict_round({"README.md": "# Ours\n"}, {"README.md": "# Base\n"}, owners=PROSE_OWNERS)

    def test_a_prose_conflict_settled_with_the_merged_bases_version_goes_to_prose(self):
        self.conflict_in_prose()
        self.take_base_version("README.md")
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_prose_conflict_is_judged_by_the_merged_base_after_the_base_moved_on(self):
        self.conflict_in_prose()
        self.base_commit({"README.md": "# Newer\n"})
        self.push({"README.md": "# Newer\n"})
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)
        self.take_base_version("README.md")
        self.assertEqual((self.wt / "README.md").read_text(), "# Base\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_prose_conflict_settled_any_other_way_is_refused(self):
        self.conflict_in_prose()
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        for settled in ("# Both\n", "# Ours\n"):
            with self.subTest(settled):
                self.push({"README.md": settled})
                self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)

    def test_a_later_round_may_not_put_the_merged_bases_prose_back(self):
        self.conflict_in_prose()
        self.push({"README.md": "# Written by the prose-writer\n"})
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.push({"README.md": "# Base\n"})
        self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)

    def test_a_fix_pass_may_not_put_the_merged_bases_prose_back(self):
        self.conflict_in_prose()
        self.take_base_version("README.md")
        self.push({"README.md": "# Written by the prose-writer\n"})
        self.write_job(**{**self.job_state(), "fix": {"head": self.head(), "passes": 1, "rerun": []}})
        self.checks("FAIL", 2)
        self.push({"README.md": "# Base\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)
        self.assertEqual(self.job_state()["stage"], "build")

    def renamed_prose_conflict(self, eol="\n", first=""):
        """Round 2 on a conflict in a prose file the branch renamed and the base edited under its old name. The branch's
        file begins with first. Returns the base's text."""
        self.set_config(prose_paths=["guide/*.md"])
        lines = [f"line {i}{eol}" for i in range(12)]
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"guide/old.md": "".join(lines)})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.conflict_round({"guide/old.md": None, "guide/new.md": "".join([first, f"ours{eol}", *lines[1:]])},
                            {"guide/old.md": "".join([f"base{eol}", *lines[1:]])},
                            owners={"prose": ["guide/old.md", "guide/new.md"], "build": ["app.py"]})
        self.ok("brief-add", JOB, "guide/new.md", "the first line was ours")
        return "".join([f"base{eol}", *lines[1:]]).encode()

    def settle_renamed_prose(self, base):
        name = re.search(r"^>>>>>>> origin/main:(.+)$", (self.wt / "guide/new.md").read_text(), re.M)[1]
        self.take_base_version("guide/new.md", name)
        self.assertEqual((self.wt / "guide/new.md").read_bytes(), base)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_conflict_in_renamed_prose_settled_with_the_merged_bases_version_goes_to_prose(self):
        self.settle_renamed_prose(self.renamed_prose_conflict())

    def test_a_conflict_in_renamed_prose_with_crlf_line_ends_goes_to_prose(self):
        self.settle_renamed_prose(self.renamed_prose_conflict("\r\n"))

    def test_a_path_in_the_files_own_text_that_the_base_does_not_have_is_skipped(self):
        base = self.renamed_prose_conflict(first=">>>>>>> origin/main:guide/example.md\n")
        self.take_base_version("guide/new.md", "guide/old.md")
        self.assertEqual((self.wt / "guide/new.md").read_bytes(), base)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_prose_conflict_in_a_file_the_base_then_renamed_is_settled_under_its_new_name(self):
        self.set_config(prose_paths=["guide/*.md"])
        self.base_renames_a_marked_file("guide/old.md", "guide/new.md",
                                        owners={"prose": ["guide/old.md"], "build": ["app.py"]})
        self.assertIn("left conflict markers in guide/new.md:", self.job("next", JOB).stdout)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "guide/new.md", "the first line was ours")
        self.push({"guide/new.md": "ours = 1\n"})
        self.assertIn("the round's commits change prose files (guide/new.md)", self.job("next", JOB).stdout)
        self.take_base_version("guide/new.md")
        self.assertIn("base = 1\n", (self.wt / "guide/new.md").read_text())
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")

    def base_takes_the_new_name(self, **old):
        """The base then has guide/new.md too, with guide/old.md as given, and a second conflict merge starts round 3.
        Returns the base's guide/new.md."""
        self.renamed_prose_conflict()
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich line?\n")
        self.ok("advance", JOB)
        newest = "".join(["base two\n", *[f"line {i}\n" for i in range(1, 12)]])
        self.base_commit({"guide/new.md": newest, **old})
        self.ok("feedback", JOB, stdin="The new one.\n")
        self.assertIn(">>>>>>> origin/main:guide/old.md\n", (self.wt / "guide/new.md").read_text())
        self.read_merged_base()
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "guide/new.md", "the first line was ours")
        return newest

    def test_a_renamed_prose_file_the_base_then_renamed_too_is_settled_with_its_newest_version(self):
        newest = self.base_takes_the_new_name(**{"guide/old.md": None})
        self.take_base_version("guide/new.md")
        self.assertEqual((self.wt / "guide/new.md").read_text(), newest)
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")

    def test_the_old_names_text_is_refused_when_the_base_has_the_new_name_too(self):
        self.base_takes_the_new_name(**{"guide/old.md": "another document\n"})
        self.push({"guide/new.md": "another document\n"})
        self.assertIn("the round's commits change prose files (guide/new.md)", self.job("next", JOB).stdout)
        self.take_base_version("guide/new.md")
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")

    def test_a_base_commit_merged_in_the_round_is_not_the_one_a_prose_conflict_is_judged_by(self):
        self.at("build", pr=5, owners=PROSE_OWNERS)
        self.push({"README.md": "# Ours\n"})
        before = self.head()
        self.base_commit({"README.md": "# Older\n"})
        older = self.git("rev-parse", "origin/main")
        self.base_commit({"README.md": "# Newer\n"})
        self.on_conflict_merge()
        began = self.head()
        self.git("reset", "-q", "--hard", before, cwd=self.wt)
        for ref in (older, began):  # the newest merge of the base now holds the older commit
            self.assertEqual(self.run_cmd(["git", "merge", ref], cwd=self.wt).returncode, 1)
            self.commit(self.wt, {"README.md": "# Both\n"})
        self.push({"README.md": "# Mine\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        self.push({"README.md": "# Older\n"})
        self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)
        self.take_base_version("README.md")
        self.assertEqual((self.wt / "README.md").read_text(), "# Newer\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_conflict_merged_in_the_round_does_not_settle_prose_that_had_none_when_it_began(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# Old\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.at("needs-human", pr=5, owners=PROSE_OWNERS)
        self.push({"README.md": "# Ours\n<<<<<<< HEAD\n"})
        before = self.head()
        self.base_commit({"README.md": "# Older\n"})
        older = self.git("rev-parse", "origin/main")
        self.base_commit({"README.md": "# Old\n"})
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Go on.\n")
        began = self.head()
        self.assertEqual((self.wt / "README.md").read_text(), "# Ours\n<<<<<<< HEAD\n")  # a clean merge
        self.git("reset", "-q", "--hard", before, cwd=self.wt)
        for ref in (older, began):
            self.assertEqual(self.run_cmd(["git", "merge", ref], cwd=self.wt).returncode, 1)
            self.commit(self.wt, {"README.md": "# Both\n"})
        self.push({"README.md": "# Old\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        lines = self.job("next", JOB).stdout.splitlines()
        self.assertEqual(lines[:2], ["stage: build", "run: builder"])
        self.assertIn("the round's commits change prose files (README.md)", lines[2])

    def conflict_with_emptied_prose(self):
        """Round 2 on a conflict in README.md, which the branch changed and the base emptied."""
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# Old\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.conflict_round({"README.md": "# Ours\n"}, {"README.md": ""}, owners=PROSE_OWNERS)

    def test_a_prose_file_the_base_emptied_may_not_be_deleted(self):
        self.conflict_with_emptied_prose()
        self.push({"README.md": None})
        self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)

    def test_a_prose_file_the_base_emptied_is_settled_with_the_empty_version(self):
        self.conflict_with_emptied_prose()
        self.take_base_version("README.md")
        self.assertEqual((self.wt / "README.md").read_bytes(), b"")
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_conflict_in_renamed_prose_settled_by_deleting_the_file_is_refused(self):
        self.renamed_prose_conflict()
        self.push({"guide/new.md": None})
        self.assertIn("the round's commits change prose files (guide/new.md)", self.job("next", JOB).stdout)

    def test_a_conflict_settled_in_the_bases_own_history_is_not_the_builders(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"guide.md": "one\n"})
        self.git("checkout", "-q", "-b", "feature", cwd=seed)
        self.commit(seed, {"guide.md": "feature\n"})
        self.git("checkout", "-q", "test/seed", cwd=seed)
        self.commit(seed, {"guide.md": "main\n"})
        self.assertEqual(self.run_cmd(["git", "merge", "feature"], cwd=seed).returncode, 1)
        self.commit(seed, {"guide.md": "An example:\n<<<<<<< HEAD\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.at("build")
        self.assert_next("build", "builder", "<header> Build round 1.")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_marker_on_a_branch_from_a_base_with_a_conflict_in_its_own_history_leaves_build(self):
        seed = self.make_worktree("seed", "test/seed")
        self.git("checkout", "-q", "-b", "feature", cwd=seed)
        self.commit(seed, {"guide.md": "feature\n"})
        self.git("checkout", "-q", "test/seed", cwd=seed)
        self.commit(seed, {"guide.md": "main\n"})
        self.git("merge", "-q", "--no-edit", "-X", "ours", "feature", cwd=seed)
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.at("build", pr=5)
        self.push({"notes.md": "An example:\n<<<<<<< HEAD\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_prose_conflict_left_over_two_merges_takes_the_newest_merged_base(self):
        self.conflict_in_prose()
        self.base_commit({"README.md": "# Newer\n"})
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich title?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="The new one.\n")
        self.read_merged_base()
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        self.push({"README.md": "# Base\n"})
        self.assertIn("the round's commits change prose files (README.md)", self.job("next", JOB).stdout)
        self.take_base_version("README.md")
        self.assertEqual((self.wt / "README.md").read_text(), "# Newer\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")

    def test_a_conflicted_changelog_leaves_build_only_with_the_merged_bases_version(self):
        self.conflict_round({"CHANGELOG.md": "- ours\n"}, {"CHANGELOG.md": "- base\n"})
        self.base_commit({"CHANGELOG.md": "- newer\n"})
        for settled in ("- ours\n- base\n", "- newer\n"):
            with self.subTest(settled):
                self.push({"CHANGELOG.md": settled})
                self.assertIn("the round's commits change CHANGELOG.md, which only `job close-out` writes",
                              self.job("next", JOB).stdout)
        self.take_base_version("CHANGELOG.md")
        self.assertEqual((self.wt / "CHANGELOG.md").read_text(), "- base\n")
        self.assert_next("gate", GATE, "none")

    def test_a_builders_rebase_in_a_later_round_is_refused(self):
        self.at_round_two()
        began = self.head()
        self.base_commit({"README.md": "# base\n"})
        self.git("rebase", "-q", "origin/main", cwd=self.wt)
        self.assert_base_refused(f"no longer holds {began[:7]}")

    def test_a_builders_rebase_onto_a_newer_base_in_round_one_is_refused(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.base_commit({"README.md": "# base\n"})
        self.git("rebase", "-q", "origin/main", cwd=self.wt)
        self.assert_base_refused(f"brought in {self.git('rev-parse', 'origin/main')[:7]}, a commit of origin/main")

    def test_a_builders_cherry_pick_from_the_base_is_refused(self):
        self.at_round_two()
        self.base_commit({"other.py": "y = 1\n"})
        self.git("cherry-pick", "origin/main", cwd=self.wt)
        picked = self.head()
        self.push({"app.py": "x = 2\n"})
        self.assert_base_refused(f"{picked[:7]} has the same patch as a commit of origin/main")

    def test_the_base_gaining_an_earlier_rounds_patch_leaves_a_clean_round_alone(self):
        self.at("build", pr=5, round=2)
        self.push({"hot.py": "h = 1\n"})
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.base_commit({"hot.py": "h = 1\n"})
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_an_empty_commit_is_not_a_cherry_pick(self):
        self.at_round_two()
        self.base_commit({"other.py": "y = 1\n"})
        seed = self.repo / ".worktrees" / "seed"
        self.git("commit", "-q", "--allow-empty", "-m", "ci", cwd=seed)
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("commit", "-q", "--allow-empty", "-m", "run ci again", cwd=self.wt)
        self.push({"app.py": "x = 2\n"})
        self.assert_next("gate", GATE, "none")

    def test_a_blocked_builds_reason_reaches_the_owner(self):
        self.at("build", pr=5, round=2)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nI need other.py from main\n")
        self.assertEqual(self.job("advance", JOB).returncode, 0)
        self.assertIn("I need other.py from main", (self.d / "decision-2.md").read_text())

    def test_a_round_that_starts_at_a_sync_base_merge_leaves_build(self):
        seed = self.make_worktree("seed", "test/seed")
        readme = [f"line {i}\n" for i in range(12)]
        self.commit(seed, {"README.md": "".join(readme)})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.at("needs-human", pr=5)
        self.push({"README.md": "".join(["ours\n", *readme[1:]])})  # an earlier round's edit, blended by the merge
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.base_commit({"README.md": "".join([*readme[:-1], "theirs\n"])})
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.job_state()["stage"], self.job_state()["round_head"]), ("build", self.head()))
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_advance_to_needs_human_needs_a_blocked_build(self):
        self.at_round_two()
        self.push({"app.py": "x = 2\n"})
        before = self.job_bytes()
        self.assertNotEqual(self.job("advance", JOB, "needs-human").returncode, 0)
        self.assertEqual(self.job_bytes(), before)
        self.assertFalse((self.d / "decision-2.md").exists())

    def test_build_with_gh_failing(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.fixtures["fail"] = [["pr", "list"]]
        self.save_fixtures()
        self.assert_fails("HTTP 401: Bad credentials")


class BuildRecordsTest(NextEnv):
    """What the close-out records: bookkeeping.md, and the files only the close-out writes."""

    EPIC = "<!-- epic:docs/a/PLAN.md step:1 -->"
    NO_DEVLOG = BOOKKEEPING.replace("- Built.", "None.")
    LABELLED = BOOKKEEPING.replace("- Built.", "- **The flag.** Built.\n- **Checks.** They pass.")
    SHARED = ("docs/a/PLAN.md", "docs/a/DEVLOG.md", "CHANGELOG.md")

    def ready(self, **fields):
        self.at("build", **fields)
        self.write("build.md", "STATUS: READY\n\n# Build\n")

    def round_two(self):
        """The builder's round 2, with nothing committed in it yet."""
        self.write_job(**{**self.job_state(), "round": 2, "round_head": self.head()})
        (self.d / "round-2").mkdir()

    def assert_refused(self, *says):
        """next names the builder with the reason, and advance changes nothing."""
        res = self.job("next", JOB)
        self.assertEqual((res.returncode, res.stderr), (0, ""))
        lines = res.stdout.splitlines()
        self.assertEqual(lines[:2], ["stage: build", "run: builder"])
        for text in says:
            self.assertIn(text, lines[2])
        self.assertNotIn(str(self.tmp), res.stdout)
        before = self.job_bytes()
        for stage in ("gate", "prose"):
            res = self.job("advance", JOB, stage)
            self.assertNotEqual(res.returncode, 0)
            self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_a_missing_file_is_refused_until_it_is_written(self):
        self.ready()
        (self.d / "bookkeeping.md").unlink()
        self.assert_refused("bookkeeping.md: the builder must write it")
        self.write_records()
        self.assert_next("gate", GATE, "none")

    def test_a_link_in_place_of_the_file_is_refused(self):
        self.ready()
        (self.d / "bookkeeping.md").rename(self.d / "elsewhere.md")
        (self.d / "bookkeeping.md").symlink_to(self.d / "elsewhere.md")
        self.assert_refused("bookkeeping.md: the builder must write it")

    def test_a_file_of_another_shape_is_refused_with_the_reason(self):
        self.ready()
        link = "- See [#8](https://example.invalid/pull/8).\n"
        for name, book, reason in (
                ("a missing heading", "## Devlog\n\n- Built.\n", "exactly two `## ` headings"),
                ("a third heading", BOOKKEEPING + "\n## More\n", "exactly two `## ` headings"),
                ("an unknown section", BOOKKEEPING.replace("None.", "### Removed\n- It."), "a section that isn't one of"),
                ("a pull request link", BOOKKEEPING.replace("None.\n", f"### Fixed\n{link}"), "write it as `#<n>`")):
            with self.subTest(name):
                self.write("bookkeeping.md", book)
                self.assert_refused(reason)

    def test_an_epic_step_needs_devlog_items(self):
        self.ready()
        for marker in (self.EPIC, "<!-- epic:docs/a/PLAN.md -->"):
            with self.subTest(marker):
                self.write_records(body=marker, book=self.NO_DEVLOG)
                self.assert_refused("Devlog of bookkeeping.md is `None.`", "needs Devlog items")
        self.write_records(body=self.EPIC, book=self.LABELLED)
        self.assert_next("gate", GATE, "none")

    def test_an_epic_steps_devlog_item_without_a_bold_label_is_refused_by_its_position(self):
        self.ready()
        for item in ("Built it.", "**Built** it.", "**Checks:** it", "**Built** it. **Checks.** ran", "** Built.** it",
                     "**.** it", "*Built.* it", "It is **Built.**", "**Built\n  it.** all", "\\**Built.** it"):
            with self.subTest(item):
                self.write_records(body=self.EPIC, book=self.LABELLED.replace("- **Checks.**", f"- {item}\n- **Checks.**"))
                self.assert_refused("item 2 of the Devlog of bookkeeping.md doesn't start with a bold label ending in a "
                                    "period: write it as `- **<Part>.** <text>`")
                self.assertNotIn(item.split("\n")[0], self.job("next", JOB).stdout)

    def test_a_label_in_a_nested_item_is_not_the_items_own(self):
        self.ready()
        self.write_records(body=self.EPIC, book=self.LABELLED.replace(
            "- **The flag.** Built.", "- Built it.\n  - **The flag.** Built."))
        self.assert_refused("item 1 of the Devlog of bookkeeping.md doesn't start with a bold label")

    def test_an_epic_steps_devlog_with_no_checks_item_is_refused(self):
        self.ready()
        for label in ("Tests", "Checks run", "checks", "All Checks", "Checks."):
            with self.subTest(label):
                self.write_records(body=self.EPIC, book=self.LABELLED.replace("**Checks.**", f"**{label}.**"))
                self.assert_refused("has no item labelled `**Checks.**`: add `- **Checks.** <what was run or tried, and "
                                    "what it showed>`")

    def test_an_epic_steps_labels_may_come_in_any_order_and_hold_any_other_character(self):
        self.ready()
        self.write_records(body=self.EPIC, book=BOOKKEEPING.replace(
            "- Built.", "- **Checks.** They pass.\n-  **The `a*b` v1.2 part.** Built.\n  More of it.\n- **X.** Y."))
        self.assert_next("gate", GATE, "none")

    def test_the_example_in_the_builders_prompt_leaves_build_on_an_epic_step(self):
        prompt = (SOURCE / ".claude" / "agents" / "builder.md").read_text()
        [example] = re.findall(r"(?ms)^```markdown\n(## Devlog\n.*?)^```$", prompt)
        self.ready()
        self.write_records(body=self.EPIC, book=example)
        self.assert_next("gate", GATE, "none")

    def test_a_job_with_no_marker_may_have_no_devlog_items(self):
        self.ready()
        self.write_records(body=f"Replaces {self.EPIC}", book=self.NO_DEVLOG)
        self.assert_next("gate", GATE, "none", advance=False)
        self.write_records(book=self.NO_DEVLOG)
        self.assert_next("gate", GATE, "none")

    def test_a_job_with_no_marker_may_have_an_unlabelled_devlog_item(self):
        self.ready()
        self.write_records(book=BOOKKEEPING)
        self.assert_next("gate", GATE, "none")

    def test_an_issue_that_cannot_be_read_is_refused(self):
        self.ready()
        (self.d / "issue.md").write_bytes(b"## Body\n\n> \xff\n")
        self.assert_refused("issue.md is missing or can't be read")
        (self.d / "issue.md").unlink()
        self.assert_refused("issue.md is missing or can't be read")
        self.write_records()
        (self.d / "issue.md").rename(self.d / "elsewhere.md")
        (self.d / "issue.md").symlink_to(self.d / "elsewhere.md")
        self.assert_refused("issue.md is missing or can't be read")

    def test_a_round_that_changes_a_file_the_close_out_writes_is_refused_until_it_is_undone(self):
        self.ready()
        for name in self.SHARED:
            with self.subTest(name):
                self.push({name: "text\n"})
                self.assert_refused(name, "`job close-out`", "undo the change", "bookkeeping.md")
                self.push({name: None})
        self.assert_next("gate", GATE, "none")

    def test_a_deleted_and_a_renamed_file_count(self):
        self.at("build")
        self.push({name: f"{name}\n" * 9 for name in self.SHARED})
        self.round_two()
        self.push({"docs/a/PLAN.md": None})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_refused("change docs/a/PLAN.md, which")
        self.push({"docs/a/PLAN.md": "docs/a/PLAN.md\n" * 9, "CHANGELOG.md": None, "NEWS.md": "CHANGELOG.md\n" * 9})
        self.assert_refused("change CHANGELOG.md, which")

    def test_other_paths_do_not_count(self):
        self.ready()
        self.push({name: "text\n" for name in ("docs/PLAN.md", "docs/a/b/PLAN.md", "docs/a/b/DEVLOG.md", "docs/a/NOTES.md",
                                               "sub/CHANGELOG.md", "PLAN.md", "packages/web/PLAN.md",
                                               "packages/web/DEVLOG.md")})
        self.assert_next("gate", GATE, "none")

    def test_an_edit_from_an_earlier_round_is_not_refused(self):
        self.at("build")
        self.push({name: "text\n" for name in self.SHARED})
        self.round_two()
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_the_files_a_base_merge_brought_in_are_not_refused(self):
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.base_commit({name: "text\n" for name in self.SHARED})
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertTrue((self.wt / "CHANGELOG.md").exists())
        self.assert_next("gate", GATE, "none")

    def test_a_merge_that_brings_back_a_base_version_is_not_refused(self):
        """The branch held the base commit before the round, so the round's merge brings in no commit of the base."""
        files = ("CHANGELOG.md", "README.md")  # one the close-out writes, one on prose_paths
        self.at("build")
        older = self.head()
        self.base_commit({name: "base\n" for name in files})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.push({name: "ours\n" for name in files})
        self.round_two()
        self.git("checkout", "-q", "-b", "side", older, cwd=self.wt)
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.git("merge", "-q", "--no-commit", "--no-ff", "side", cwd=self.wt)
        self.git("checkout", "-q", "origin/main", "--", *files, cwd=self.wt)
        self.git("commit", "-q", "-m", "merge side", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.assertEqual(self.git("diff", "--name-only", f"{self.job_state()['round_head']}..HEAD", cwd=self.wt).split(),
                         list(files))
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_fix_pass_looks_at_the_whole_round(self):
        self.at("build")
        self.push({"CHANGELOG.md": "text\n"})
        self.write_job(**{**self.job_state(), "fix": {"head": self.head(), "passes": 1, "rerun": []}})
        self.checks("FAIL")
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_refused("change CHANGELOG.md, which")

    def test_a_prose_glob_does_not_hide_the_close_out(self):
        self.set_config(prose_paths=["*.md"])
        self.ready()
        self.push({"CHANGELOG.md": "text\n"})
        self.assert_refused("change CHANGELOG.md, which only `job close-out` writes")

    def test_undoing_the_prose_writers_edit_in_a_fix_pass_leaves_build(self):
        """A job specced before the rule may still have a shared file in owners.prose."""
        self.set_config(prose_paths=["*.md"])
        self.ready(pr=5, owners={"prose": ["CHANGELOG.md"], "build": ["app.py"]})
        self.ok("advance", JOB, "prose")
        self.push({"CHANGELOG.md": "text\n"})
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nx\n")
        self.ok("advance", JOB, "gate")
        self.checks("FAIL")
        self.ok("advance", JOB, "build")
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_refused("change CHANGELOG.md, which", "undo the change")
        self.push({"CHANGELOG.md": None})
        self.assert_next("gate", GATE, "none")

    def test_a_job_with_no_build_files_needs_no_file_until_it_commits(self):
        self.ready(owners=PROSE_ONLY)
        (self.d / "bookkeeping.md").unlink()
        self.assert_refused("bookkeeping.md: the builder must write it")
        self.git("reset", "-q", "--hard", "origin/main", cwd=self.wt)
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.")


class BuildRouteTest(RouteEnv):
    """`job advance` from the build stage."""

    def test_build_ready_with_prose_work_goes_to_prose(self):
        self.at("build", owners=PROSE_OWNERS)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_route("prose", "prose-writer")

    def test_build_ready_without_prose_work_goes_to_gate(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_route("gate", GATE)

    def test_build_blocked_goes_to_needs_human(self):
        self.at("build")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_route("needs-human", "none")


if __name__ == "__main__":
    unittest.main()
