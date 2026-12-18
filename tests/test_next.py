import os
import unittest
from datetime import datetime
from pathlib import Path

from tests.stage_env import BRANCH, GATE, JOB, NO_OWNERS, PROSE_OWNERS, ROUTED, NextEnv, RouteEnv


class NextTest(NextEnv):
    """`job next` prints the stage, the run and the prompt, and changes nothing."""

    # ---- intake

    def test_intake_without_intake_md(self):
        self.write_job()
        self.assert_next("intake", "intake", "<header>")

    def test_intake_accept_unrouted(self):
        self.write_job()
        self.write_intake()
        self.assert_next("intake", f"factory/bin/job route {JOB}", "none")

    def test_intake_accept_routed(self):
        self.write_job(agents=ROUTED)
        self.write_intake()
        self.assert_next("spec", "spec-writer", "<header>")

    def test_intake_needs_info(self):
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        self.assert_next("needs-info", "none", "none")

    def test_intake_reject(self):
        self.write_job()
        self.write_intake(decision="REJECT")
        self.assert_next("rejected", "none", "none")

    def test_needs_info(self):
        self.write_job(stage="needs-info")
        self.assert_next("needs-info", "none", "none")

    # ---- spec

    def test_spec_valid(self):
        self.spec()
        self.assert_next("build", "builder", "<header> Build round 1.")

    def test_spec_refused(self):
        self.spec(brief="")
        self.assert_next("spec", "spec-writer", "spec.md has no `## Docs brief` section: write `none` "
                                                "or one `### <path>` per prose file")

    # ---- build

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

    def test_build_round_one_with_no_commit(self):
        self.at("build")
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("build", "builder", "<header> Build round 1.")

    def test_build_fix_round_after_review_changes_runs_the_builder(self):
        self.changes(1)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertEqual(self.job("advance", JOB, "build").returncode, 0)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")
        self.push({"app.py": "x = 2\n"})
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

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
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        res = self.job("feedback", JOB, stdin="Rename it.\n")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_next("build", "builder", "<header> Build round 2. The user gave feedback: read feedback-1.md "
                                             "and address it, push, and update build.md for round 2.")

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

    def test_build_with_gh_failing(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.fixtures["fail"] = [["pr", "list"]]
        self.save_fixtures()
        self.assert_fails("HTTP 401: Bad credentials")

    # ---- prose

    def test_prose_ready(self):
        self.to_prose()
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_prose_blocked(self):
        self.to_prose()
        self.write("prose.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_next("needs-human", "none", "none")

    def test_prose_ready_without_a_round_log(self):
        self.to_prose()
        self.write("prose.md", "STATUS: READY\n\n## Log\nchecked\n")
        self.assert_next("prose", "prose-writer", "prose.md has no `### Round 1` under `## Log`: "
                                                  "the writer must rewrite prose.md for this round")

    def test_prose_without_prose_md(self):
        self.to_prose()
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.")

    def test_a_blocked_prose_md_from_an_earlier_round_does_not_skip_the_writer(self):
        self.prose_round_two("STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB, "needs-human")
        self.ok("feedback", JOB, stdin="Unblocked: say it plainly.\n")
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "README.md", "say it plainly")
        self.ok("advance", JOB, "prose")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_ready_prose_md_from_before_a_fix_pass_gets_the_prose_prompt(self):
        self.prose_round_two("STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.ok("advance", JOB, "gate")
        self.checks("FAIL")
        self.ok("advance", JOB, "build")
        self.push({"app.py": "x = 2\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "README.md", "a new flag")
        self.ok("advance", JOB, "prose")
        self.assert_next("prose", "prose-writer", "<header> Prose round 1.")
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_prose_with_a_git_failure(self):
        self.to_prose()
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        state = self.job_state()
        self.write_job(**{**state, "prose": {**state["prose"], "head": "0" * 40}})
        self.assert_fails("failed")

    def test_prose_ready_without_owners(self):
        self.to_prose()
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.drop_owners()
        self.assert_next("prose", "none", NO_OWNERS)

    # ---- gate

    def test_gate_without_checks_md(self):
        self.at("gate", pr=5)
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_pass(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.assert_next("review", "reviewer-code, reviewer-adversarial", "<header> Review round 1.")

    def test_gate_fail_starts_a_fix_pass(self):
        self.at("gate", pr=5)
        self.checks("FAIL")
        self.assert_next("build", "builder", "<header> Build round 1, fix pass 1. The gate failed: read round-1/checks.md "
                                             "and checks.log, fix it, push, and update build.md. It is yours because of the files changed "
                                             f"since the merge base {self.git('rev-parse', 'origin/main')[:7]}.")

    def test_gate_fail_past_max_fix_passes(self):
        self.past_max_fix_passes()
        self.assert_next("needs-human", "none", "none")

    def test_gate_with_an_unpushed_small_conflict_merge(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.write_job(**{**self.job_state(), "small_conflict": {"base": "a", "head": "b", "files": ["app.py"],
                                                                 "lines": 2, "small_lines": 20}})
        self.assert_next("gate", "none", "the merge commit was gated but not pushed: report it and stop")

    def test_gate_with_an_unpushed_small_conflict_merge_and_no_checks_md(self):
        self.at("gate", pr=5, small_conflict={"base": "a", "head": "b", "files": ["app.py"], "lines": 2,
                                              "small_lines": 20})
        self.assert_next("gate", f"factory/bin/job resolve-check {JOB}", "none")

    def test_gate_with_checks_md_for_another_commit(self):
        self.at("gate", pr=5)
        self.write("round-1/checks.md", "GATE: PASS\nCOMMIT: " + self.git("rev-parse", "origin/main") + "\n")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_with_no_gate_verdict(self):
        self.at("gate", pr=5)
        self.checks("MAYBE")
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_pass_without_owners(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.drop_owners()
        self.assert_next("gate", "none", NO_OWNERS)

    def test_gate_fail_past_max_fix_passes_without_owners(self):
        self.past_max_fix_passes()
        self.drop_owners()
        self.assert_next("needs-human", "none", "none")

    # ---- review

    def test_review_missing_and_malformed(self):
        self.at("review", pr=5)
        self.review("code", "VERDICT: CHANGES\n\n## Findings\n1. fix it\n")
        self.assert_next("review", "reviewer-code, reviewer-adversarial",
                         "reviewer-code: Rewrite round-1/review-code.md: finding 1 has tag none, not [build] or "
                         "[prose]. reviewer-adversarial: Write round-1/review-adversarial.md now.")

    def test_review_all_pass(self):
        self.at("review", pr=5)
        self.checks("PASS")
        for r in ("code", "adversarial"):
            self.review(r, "VERDICT: PASS\n")
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")

    def test_review_changes_before_the_limit(self):
        self.changes(1)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_review_changes_at_the_limit(self):
        self.changes(3)
        self.assert_next("needs-human", "none", "none")

    def test_review_all_pass_without_owners(self):
        self.at("review", pr=5)
        self.checks("PASS")
        for r in ("code", "adversarial"):
            self.review(r, "VERDICT: PASS\n")
        self.drop_owners()
        self.assert_next("review", "none", NO_OWNERS)

    # ---- approve and after

    def test_approve_approve(self):
        self.at("approve", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_next("approved", "none", "none")

    def test_approve_approve_with_an_escalate_path(self):
        self.at("approve", pr=5)
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_next("approve", "approver", "Rewrite decision.md as ESCALATE, naming .claude/x.md: "
                                                "they match protected_paths or escalate_paths.")

    def test_approve_escalate(self):
        self.at("approve", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_next("needs-human", "none", "none")

    def test_approve_without_decision_md(self):
        self.at("approve", pr=5)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")

    def test_approved_with_a_small_conflict(self):
        self.at("approved", pr=5, small_conflict={"base": "a", "head": "b", "files": ["app.py"],
                                                  "lines": 2, "small_lines": 20})
        self.assert_next("approved", f"factory/bin/job resolve-check {JOB}", "none")

    def test_approved_without_a_small_conflict(self):
        self.at("approved", pr=5)
        self.assert_next("approved", "none", "none")

    def test_approved_with_a_small_conflict_in_a_dirty_worktree(self):
        self.small_conflict()
        (self.wt / "stray.txt").write_text("x\n")
        self.assert_next("approved", "none", "the worktree has uncommitted changes or an unfinished merge: have "
                                             "the owner clean it or run `git merge --abort`, then run next again")

    def test_approved_with_a_small_conflict_mid_merge(self):
        self.small_conflict()
        git_dir = self.git("rev-parse", "--absolute-git-dir", cwd=self.wt)
        (Path(git_dir) / "MERGE_HEAD").write_text(self.head() + "\n")
        self.assert_next("approved", "none", "the worktree has uncommitted changes or an unfinished merge: have "
                                             "the owner clean it or run `git merge --abort`, then run next again")

    def test_approved_with_a_small_conflict_the_resolver_never_committed(self):
        self.small_conflict()
        self.assert_next("approved", "conflict-resolver",
                         f"<header> SMALL-CONFLICT {JOB} base={'a' * 40} files=[\"app.py\"] lines=2 small_lines=20 "
                         "model=resolver-model")

    def test_approved_with_a_small_conflict_the_resolver_committed(self):
        self.small_conflict()
        self.commit(self.wt, {"app.py": "x = 4\n"})
        self.assert_next("approved", f"factory/bin/job resolve-check {JOB}", "none")

    def test_approved_with_an_accepted_small_conflict_merge(self):
        self.small_conflict(merge="c" * 40)
        self.assert_next("approved", "none", "none")

    def test_needs_human(self):
        self.at("needs-human", pr=5)
        self.assert_next("needs-human", "none", "none")

    def test_merged(self):
        self.write_job(stage="merged", pr=5)
        self.assert_next("merged", "none", "none")

    # ---- the command

    def test_unknown_job_is_refused(self):
        res = self.job("next", "999-nothing")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no job 999-nothing", res.stderr)

    def test_next_takes_exactly_one_job(self):
        self.write_job()
        for args in ((), (JOB, "build")):
            res = self.job("next", *args)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("bad arguments", res.stderr)

    def test_help_lists_next(self):
        self.assertIn("job next <job>", self.job("--help").stdout)


class RouteTableTest(RouteEnv):
    """ADR 9's route table: `job advance` takes the stage `job next` picks, refuses every other one, and logs the move."""

    # ---- one test per row

    def test_build_ready_with_prose_work_goes_to_prose(self):
        self.at("build", owners=PROSE_OWNERS)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_route("prose", "prose-writer")

    def test_build_ready_without_prose_work_goes_to_gate(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_route("gate", GATE)

    def test_prose_ready_goes_to_gate(self):
        self.to_prose()
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.assert_route("gate", GATE)

    def test_build_blocked_goes_to_needs_human(self):
        self.at("build")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_route("needs-human", "none")

    def test_prose_blocked_goes_to_needs_human(self):
        self.to_prose()
        self.write("prose.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_route("needs-human", "none")

    def test_gate_pass_goes_to_review(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.assert_route("review", "reviewer-code, reviewer-adversarial")

    def test_gate_fail_goes_to_a_build_fix_pass(self):
        self.at("gate", pr=5)
        self.checks("FAIL")
        self.assert_route("build", "builder")

    def test_gate_fail_past_max_fix_passes_goes_to_needs_human(self):
        self.past_max_fix_passes()
        self.assert_route("needs-human", "none")

    def test_review_all_pass_goes_to_approve(self):
        self.reviewed("VERDICT: PASS\n")
        self.checks("PASS")
        self.assert_route("approve", "approver")

    def test_review_changes_with_only_build_findings_goes_to_build(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n")
        self.assert_route("build", "builder")

    def test_review_changes_with_build_and_prose_findings_goes_to_build_then_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n2. [prose] README.md reword it\n")
        self.assert_route("build", "builder")
        self.ready_build(2)
        self.assert_route("prose", "prose-writer")

    def test_review_changes_with_only_prose_findings_goes_to_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n")
        self.assert_route("prose", "prose-writer")

    def test_review_changes_at_the_limit_with_only_prose_findings_goes_to_needs_human(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n", n=3)
        self.assert_route("needs-human", "none")

    # ---- the stages outside the table

    def test_intake_accept_goes_to_spec(self):
        self.write_job(agents=ROUTED)
        self.write_intake()
        self.assert_route("spec", "spec-writer")

    def test_spec_valid_goes_to_build(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n## Docs brief\nnone\n"
                              "\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")
        self.assert_route("build", "builder")

    def test_spec_refused_stays_in_spec(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n")
        self.assert_refused("spec", "spec-writer", {"build"})

    def test_approve_approve_goes_to_approved(self):
        self.at("approve", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.assert_route("approved", "none")

    def test_approve_escalate_goes_to_needs_human(self):
        self.at("approve", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_route("needs-human", "none")

    def test_approved_refuses_the_gate_and_prose(self):
        self.at("approved", pr=5)
        self.assert_refused("approved", "none", {"gate", "prose"})

    # ---- the cases ADR 9 is for

    def test_a_round_with_only_build_findings_skips_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n")
        self.ok("advance", JOB)
        self.ready_build(2)
        self.assert_next("gate", GATE, "none", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "gate"])
        self.assertEqual(self.job_state()["round"], 2)

    def test_a_round_with_only_prose_findings_skips_the_builder(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["round"], 2)
        self.assertEqual((self.d / "brief-add.md").read_text(), "# Brief additions\n\nnone\n")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 2\nreworded\n")
        self.assert_next("gate", GATE, "none", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["prose", "gate"])

    def test_a_ready_fix_pass_after_the_writer_ran_this_round_goes_to_gate(self):
        self.at("build", owners=PROSE_OWNERS)
        self.write_job(**{**self.job_state(), "prose": {"head": self.head(), "files": ["README.md"],
                                                        "mode": "brief", "round": 1, "briefed": 0}})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assert_next("gate", GATE, "none")

    def test_a_build_blocked_before_the_writer_first_ran_still_gets_prose(self):
        self.feedback_round(prose_ran=False)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_prose_findings_survive_a_blocked_fix_pass(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n2. [prose] README.md reword it\n")
        self.ok("advance", JOB)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.ready_build(3)
        self.assert_next("prose", "prose-writer", "<header> Prose round 3.")

    def test_prose_findings_the_writer_handled_do_not_send_a_later_build_to_prose(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n2. [prose] README.md reword it\n")
        self.ok("advance", JOB)
        self.ready_build(2)
        self.ok("advance", JOB)
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 2\nreworded\n")
        self.ok("advance", JOB)
        self.checks("FAIL", 2)
        self.ok("advance", JOB)
        self.ready_build(3)
        self.assert_next("gate", GATE, "none", advance=False)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "prose", "gate", "build", "gate"])

    def test_feedback_with_a_brief_add_goes_to_prose(self):
        self.feedback_round()
        self.ok("brief-add", JOB, "README.md", "the colour is dark grey")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_feedback_without_a_brief_add_goes_to_gate(self):
        self.feedback_round()
        self.assert_next("gate", GATE, "none")

    # ---- unblocking a needs-human job

    def test_a_blocked_build_comes_back_only_through_feedback(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human"])
        self.assert_unblocked_only_by_feedback(1)

    def test_a_review_at_the_limit_comes_back_only_through_feedback(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n", n=3)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human"])
        self.assert_unblocked_only_by_feedback(3)

    def test_feedback_before_a_second_park_does_not_unblock_it(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich grey?\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human", "build", "needs-human"])
        first, second = (datetime.fromisoformat(e["at"].replace("Z", "+00:00")).timestamp()
                         for e in self.events() if e["to"] == "needs-human")
        middle = (first + second) / 2
        os.utime(self.d / "feedback-1.md", (middle, middle))
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"job feedback {JOB}", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(len(self.events()), 3)
        self.ok("feedback", JOB, stdin="Dark slate.\n")
        self.assertEqual(self.job_state()["stage"], "build")

    def test_a_torn_events_line_is_refused_naming_the_line(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB)
        self.write("feedback-1.md", "# Feedback 1\n\nnewer\n")
        for torn in ('{"kind": "advance", "to": "needs-', '{"kind": "advance", "to": "needs-human"}'):
            with self.subTest(torn=torn):
                with (self.d / "events.jsonl").open("a") as f:
                    f.write(torn + "\n")
                before = self.job_bytes()
                for args in (("advance", JOB, "build"), ("feedback", JOB)):
                    res = self.job(*args, stdin="Go on.\n")
                    self.assertNotEqual(res.returncode, 0)
                    self.assertIn(f"{self.d / 'events.jsonl'} line 2 is not an event", res.stderr)
                    self.assertNotIn("Traceback", res.stderr)
                    self.assertEqual(self.job_bytes(), before)
                lines = (self.d / "events.jsonl").read_text().splitlines()
                (self.d / "events.jsonl").write_text(lines[0] + "\n")

    def test_a_line_that_is_not_utf8_is_refused_naming_the_line(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB)
        self.write("feedback-1.md", "# Feedback 1\n\nnewer\n")
        with (self.d / "events.jsonl").open("ab") as f:
            f.write(b'{"kind": "advance", "to": "build", "note": "caf\xe9"}\n')  # saved as Latin-1 by an editor
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"{self.d / 'events.jsonl'} line 2 is not an event", res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_an_events_file_without_a_final_newline_keeps_one_event_per_line(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB)
        path = self.d / "events.jsonl"
        path.write_text(path.read_text().rstrip("\n"))  # an editor that drops the final newline
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.assertEqual(self.stages(), ["needs-human", "build"])
        for event in self.events():
            self.assertEqual(set(event), {"at", "kind", "from", "to", "round"})

    def test_a_move_that_cannot_be_logged_leaves_job_json_unchanged(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        (self.d / "events.jsonl").mkdir()
        before = self.job_bytes()
        res = self.job("advance", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("could not log the move to events.jsonl, so job.json is unchanged", res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_a_job_parked_before_events_needs_job_feedback(self):
        self.at("needs-human", pr=5)
        self.write("decision.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("feedback-1.md", "# Feedback 1\n\nnewer than decision.md\n")
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"use `job feedback {JOB}`", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertFalse((self.d / "events.jsonl").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual(self.stages(), ["build"])

    def test_feedback_on_an_escalated_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_feedback_on_an_approved_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_approved_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_escalated_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_a_feedback_whose_save_is_refused_renames_nothing(self):
        self.at("approved", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.refuse_feedback_on_save()
        self.assertEqual((self.d / "decision.md").read_text(), "APPROVE\n\nFine.\n")
        self.assertFalse((self.d / "decision-1.md").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual((self.d / "decision-1.md").read_text(), "APPROVE\n\nFine.\n")
        self.assertFalse((self.d / "decision.md").exists())

    def test_a_refused_feedback_leaves_the_conflict_path_working(self):
        self.set_config(conflicts={"small_lines": 20, "model": "resolver-model"})
        self.at("approved", pr=5)
        sc = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20}
        self.write_job(**{**self.job_state(), "small_conflict": sc})
        self.write("decision.md", "APPROVE\n\nFine.\n")
        self.refuse_feedback_on_save()
        state = self.job_state()
        state["small_conflict"]["checked"] = self.head()  # what resolve-check records before it advances
        self.write_job(**state)
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["stage"], "gate")

    # ---- no move, no event

    def test_advance_without_a_stage_refuses_when_next_keeps_the_stage(self):
        self.at("build")
        before = self.job_bytes()
        self.assert_next("build", "builder", "<header> Build round 1.")
        res = self.job("advance", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("next picks build, the stage it is in", res.stderr)
        for line in ("stage: build", "run: builder", "prompt: <header> Build round 1."):
            self.assertIn(line, res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertFalse((self.d / "events.jsonl").exists())

    def test_next_and_a_refused_advance_write_no_event(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("next", JOB)
        self.assertNotEqual(self.job("advance", JOB, "prose").returncode, 0)
        self.assertFalse((self.d / "events.jsonl").exists())


class AdvanceByIdTest(NextEnv):
    """`job advance` by job id or issue number, and the review retry rule's exempt escalation."""

    def review_without_owners(self, adversarial=None):
        """A review round with no owners, where review-adversarial.md is missing or is malformed with this text:
        review -> needs-human is exempt from the route, so the escalation goes through."""
        self.at("review", pr=5)
        state = self.job_state()
        state.pop("owners")
        self.write_job(**state)
        self.review("code", "VERDICT: PASS\n")
        if adversarial:
            self.review("adversarial", adversarial)
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")

    def test_a_missing_review_without_owners_is_exempt(self):
        self.review_without_owners()

    def test_a_malformed_review_without_owners_is_exempt(self):
        self.review_without_owners("VERDICT: CHANGES\n\n## Caused by this change\n1. untagged\n")

    def fenced_review(self, adversarial):
        """A review round with owners where review-adversarial.md is malformed only once its code fences are read as
        code: review -> needs-human is exempt, so the escalation goes through."""
        self.at("review", pr=5)
        self.review("code", "VERDICT: PASS\n")
        self.review("adversarial", adversarial)
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")

    def test_a_review_whose_only_finding_is_fenced_is_exempt(self):
        self.fenced_review("VERDICT: CHANGES\n\n## Caused by this change\n```\n1. [build] x\n```\n")

    def test_a_fenced_heading_before_the_real_section_is_exempt(self):
        self.fenced_review("VERDICT: CHANGES\n\n## Summary\n```markdown\n## Caused by this change\n"
                           "1. [build] <title>\n```\n\n## Caused by this change\n1. untagged finding\n")

    def test_advance_by_issue_number(self):
        self.at("review", pr=5)
        self.checks("PASS")
        self.review("code", "VERDICT: PASS\n")
        self.review("adversarial", "VERDICT: PASS\n")
        res = self.job("advance", str(self.job_state()["issue"]), "approve")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approve")

    def test_a_refused_advance_by_issue_number(self):
        self.at("review", pr=5)
        self.review("code", "VERDICT: PASS\n")
        before = self.job_bytes(JOB)
        res = self.job("advance", str(self.job_state()["issue"]), "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_bytes(JOB), before)

    def test_an_unknown_issue_number_is_refused(self):
        self.at("review", pr=5)
        res = self.job("advance", "999", "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no job for issue #999", res.stderr)

    def test_an_unknown_job_id_is_refused(self):
        self.at("review", pr=5)
        res = self.job("advance", "999-nope", "approve")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no job 999-nope", res.stderr)


if __name__ == "__main__":
    unittest.main()
