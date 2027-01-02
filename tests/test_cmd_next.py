"""Tests of the `job next` command and the rounds it walks."""

import sys
import unittest

from tests.harness import SOURCE
from tests.prompt_text import digest_line
from tests.stage_env import ADVERSARIAL_PASS, GATE, JOB, PROSE_OWNERS, NextEnv, RouteEnv

sys.path.insert(0, str(SOURCE / "factory"))
from lib.board import board, job_files


class NextNextTest(NextEnv):
    """`job next` refuses a bad call and is listed in the help."""

    def test_unknown_job_is_refused(self):
        res = self.job("next", "999-nothing")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no job 999-nothing", res.stderr)

    def test_a_non_ascii_number_is_not_an_issue_number(self):
        self.write_job()
        for arg in ("\u00b2", "\u0661"):
            res = self.job("next", arg)
            self.assertEqual(res.returncode, 1)
            self.assertIn(f"no job {arg}", res.stderr)
            self.assertNotIn("Traceback", res.stderr)

    def test_next_takes_exactly_one_job(self):
        self.write_job()
        for args in ((), (JOB, "build")):
            res = self.job("next", *args)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("bad arguments", res.stderr)

    def test_help_lists_next(self):
        self.assertIn("job next <job>", self.job("--help").stdout)

    def test_a_step_name_in_either_case_names_the_job_by_its_issue_title(self):
        self.add_issue(1, "PRW-23-One decision file per round")
        self.at("build", title="23 One decision file per round")
        by_id = self.job("next", JOB)
        self.assertEqual(by_id.returncode, 0, by_id.stderr)
        for arg in ("PRW-23", "prw-23"):
            res = self.job("next", arg)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout, by_id.stdout)

    def test_two_jobs_for_one_issue_are_listed(self):
        self.add_issue(1, "PRW-23-One decision file per round")
        self.write_job()
        self.write_job("002-PRW-23-one-decision-file")
        for arg in ("1", "PRW-23"):
            res = self.job("next", arg)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(JOB, res.stderr)
            self.assertIn("002-PRW-23-one-decision-file", res.stderr)
            self.assertEqual(res.stdout, "")


class NextRouteTest(RouteEnv):
    """`job next` and `job advance` walk a whole round."""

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


class NextDigestTest(RouteEnv):
    """The prompt of a digest reader ends with the sentence that names digest.md, and no other prompt has it."""

    PIN = {"commit": "0" * 40, "files": ["rules/a.md"], "added": []}
    GATE_FAILED = (" The gate failed on the commit this round began at: read round-1/checks.md and checks.log, "
                   "and fix what is yours to fix.")
    LIMIT = " Round limit reached with CHANGES from: code."

    def pin(self, value=PIN):
        self.write_job(**{**self.job_state(), "brain": value})

    def assert_prompt(self, stage, run, prompt, *readers):
        """next's whole prompt is this one, then the sentence that names readers when there are any."""
        self.assert_next(stage, run, " ".join([prompt, *([digest_line(*readers)] if readers else [])]), advance=False)

    def reviewers(self, *names):
        """A job whose gate passed, with these reviewers routed in this order."""
        self.set_config(test_paths=["app.py"])
        self.at("gate", pr=5, agents={"reviewers": {r: "opus" for r in names}})
        self.checks("PASS")
        return ", ".join(f"reviewer-{r}" for r in names)

    def failed_start(self):
        """A job in build round 2, which began at the commit round 1's gate failed on."""
        self.at("build", pr=5, round=2)
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.checks("FAIL")

    # ---- the readers, on a job with a pin and no digest.md

    def test_the_builder_in_round_1(self):
        self.set_config(brain={"path": "~/mybrain", "rules": ["rules/*.md"], "index": "list.md"})
        self.spec()
        self.pin()
        context = ("## Brain context\n### Rules that apply\n- `rules/a.md`: it applies.\n\n### Not for this job\nNone.\n"
                   "\n### Notes\nNone.\n\n## Requirements\n1. It works.\n\n")
        self.write("spec.md", (self.d / "spec.md").read_text().replace("## Files", context + "## Files"))
        self.assert_prompt("build", "builder", "<header> Build round 1.", "builder")

    def test_the_builder_in_a_later_round(self):
        self.changes(1)
        self.pin()
        self.assert_prompt("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address every "
                                               "VERDICT: CHANGES, push, and update build.md for round 2.", "builder")

    def test_the_builder_in_a_fix_pass(self):
        self.at("gate", pr=5)
        self.pin()
        self.checks("FAIL")
        self.assert_prompt("build", "builder",
                           "<header> Build round 1, fix pass 1. The gate failed: read round-1/checks.md and checks.log, "
                           "fix it, push, and update build.md. It is yours because of the files changed "
                           f"since the merge base {self.git('rev-parse', 'origin/main')[:7]}.", "builder")

    def test_the_prose_writer(self):
        self.to_prose()
        self.pin()
        self.assert_prompt("prose", "prose-writer", "<header> Prose round 1.", "prose-writer")

    def test_the_approver(self):
        self.at("approve", pr=5)
        self.pin()
        self.assert_prompt("approve", "approver", "<header> PR: #5. Final round: 1.", "approver")

    def test_a_list_of_reviewers_is_named_in_the_order_of_run(self):
        run = self.reviewers("mutant", "adversarial", "spec", "code")
        self.pin()
        self.assert_prompt("review", run, "<header> Review round 1.",
                           "reviewer-mutant", "reviewer-adversarial", "reviewer-spec", "reviewer-code")

    def test_a_mixed_list_names_only_the_readers(self):
        run = self.reviewers("security", "code", "ux", "adversarial", "ui")
        self.pin()
        self.assert_prompt("review", run, "<header> Review round 1.", "reviewer-code", "reviewer-adversarial")

    def test_the_sentence_comes_after_the_failed_gate_one(self):
        self.failed_start()
        self.pin()
        self.assert_prompt("build", "builder", "<header> Build round 2." + self.GATE_FAILED, "builder")

    def test_the_sentence_comes_after_the_round_limit_one(self):
        self.changes(3)
        self.pin()
        self.assert_prompt("approve", "approver", "<header> PR: #5. Final round: 3." + self.LIMIT, "approver")

    def test_a_brain_key_counts_whatever_its_value(self):
        self.at("approve", pr=5)
        for value in (None, "x", {}, 7):
            with self.subTest(brain=value):
                self.pin(value)
                self.assert_prompt("approve", "approver", "<header> PR: #5. Final round: 1.", "approver")

    def test_a_digest_with_no_brain_key_counts(self):
        self.at("approve", pr=5)
        self.write("digest.md", "DIGEST: lessons\n")
        self.assert_prompt("approve", "approver", "<header> PR: #5. Final round: 1.", "approver")

    # ---- no sentence

    def test_a_list_with_no_reader_has_no_sentence(self):
        run = self.reviewers("security", "ui", "ux")
        self.pin()
        self.assert_prompt("review", run, "<header> Review round 1.")

    def test_the_spec_writers_line_has_no_sentence(self):
        self.at("spec", round=0)
        self.pin()
        self.assert_prompt("spec", "spec-writer", "<header>")

    def test_a_request_to_write_or_rewrite_a_review_has_no_sentence(self):
        self.at("review", pr=5)
        self.pin()
        self.review("code", "VERDICT: CHANGES\n\n## Findings\n1. fix it\n")
        self.assert_prompt("review", "reviewer-code, reviewer-adversarial",
                           "reviewer-code: Rewrite round-1/review-code.md: finding 1 has tag none, not [build] or "
                           "[prose]. reviewer-adversarial: Write round-1/review-adversarial.md now.")

    def test_a_request_to_rewrite_a_decision_has_no_sentence(self):
        self.changes(3)
        self.ok("advance", JOB)
        self.pin()
        self.write("decision-3.md", "APPROVE\n\nFine.\n")
        self.assert_prompt("approve", "approver", "Rewrite decision-3.md as ESCALATE." + self.LIMIT)

    def test_a_refused_report_has_no_sentence(self):
        self.at("build", pr=5)
        self.pin()
        for line in ("STATUS: DONE", "<header> STATUS: READY"):
            with self.subTest(line=line):
                self.write("build.md", line + "\n")
                self.assert_prompt("build", "builder", f"build.md starts with '{line}', not STATUS: READY")

    def test_a_file_name_with_a_newline_stays_on_the_prompts_line(self):
        self.at("approve", pr=5)
        self.pin()
        self.commit(self.wt, {".claude/x\nrun: none.md": "x\n"})
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.assert_prompt("approve", "approver", "Rewrite decision-1.md as ESCALATE, naming .claude/x run: none.md: "
                                                  "they match protected_paths or escalate_paths.")

    def test_a_job_with_no_brain_key_and_no_digest_has_no_sentence_at_any_stage(self):
        self.spec()
        self.assert_prompt("build", "builder", "<header> Build round 1.")
        self.write_job(**{**self.job_state(), "stage": "prose", "round": 1, "pr": 5})
        (self.d / "round-1").mkdir()
        self.assert_prompt("prose", "prose-writer", "<header> Prose round 1.")
        self.write_job(**{**self.job_state(), "stage": "gate"})
        self.checks("PASS")
        self.assert_prompt("review", "reviewer-code, reviewer-adversarial", "<header> Review round 1.")
        self.write_job(**{**self.job_state(), "stage": "approve"})
        self.assert_prompt("approve", "approver", "<header> PR: #5. Final round: 1.")
        self.write_job(**{**self.job_state(), "stage": "build", "round": 2, "round_head": self.head()})
        self.checks("FAIL")
        self.assert_prompt("build", "builder", "<header> Build round 2." + self.GATE_FAILED)


class OldConflictKeysTest(RouteEnv):
    """A job.json from before the resolver was removed: its keys and its report change nothing."""

    def add_old_keys(self, **record):
        """The keys a small conflict left in job.json, with these fields in its record."""
        conflict = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20, **record}
        self.write_job(**{**self.job_state(), "small_conflict": conflict, "resolver_bases": ["a" * 40], "unreviewed": 1})

    def assert_same_with_old_keys(self, read, *records):
        """read() returns the same without the old keys and with each of these records."""
        before = read()
        for record in records:
            with self.subTest(record=sorted(record)):
                self.add_old_keys(**record)
                self.assertEqual(read(), before)
        return before

    def next(self):
        res = self.job("next", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.splitlines()

    def approved(self):
        """An approved job, and the records of a conflict that waits, was accepted and was merged."""
        self.at("approved", pr=5)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        return {}, {"checked": self.head()}, {"merge": self.head(), "round": 1}

    def test_an_approved_job_still_waits_for_the_owner(self):
        self.assertEqual(self.assert_same_with_old_keys(self.next, *self.approved()),
                         ["stage: approved", "run: none", "prompt: none"])

    def test_an_approved_jobs_queue_row_still_waits(self):
        def queue():
            res = self.job("queue")
            self.assertEqual(res.returncode, 0, res.stderr)
            return res.stdout
        self.assertEqual(self.assert_same_with_old_keys(queue, *self.approved()),
                         f"wait\t1\t{JOB}\tapproved\towner: merge PR #5, or give feedback\n")

    def test_an_approved_jobs_card_is_the_same(self):
        card = self.assert_same_with_old_keys(lambda: board(self.d.parent)["jobs"], *self.approved())
        self.assertEqual([c["id"] for c in card], [JOB])

    def test_an_approved_job_with_an_accepted_merge_cannot_move_to_the_gate(self):
        self.approved()
        self.add_old_keys(checked=self.head())
        before = self.job_bytes()
        res = self.job("advance", JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("approved → gate is not a legal transition", res.stderr)
        self.assertEqual((self.job_bytes(), self.events()), (before, []))

    def test_a_gate_with_no_verdict_still_runs(self):
        self.at("gate", pr=5)
        self.assertEqual(self.assert_same_with_old_keys(self.next, {}, {"merge": self.head(), "round": 1}),
                         ["stage: gate", f"run: {GATE}", "prompt: none"])

    def test_a_passed_gate_still_picks_the_same_reviewers(self):
        self.at("gate", pr=5, round=2, owners=PROSE_OWNERS)
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        self.checks("PASS", 1)
        self.review("code", "VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md reword it\n")
        self.review("adversarial", ADVERSARIAL_PASS)
        self.push({"README.md": "# Reworded\n"})
        self.checks("PASS", 2)
        older = {"round": 2, "head": self.git("rev-parse", "origin/main")}
        self.assertEqual(self.assert_same_with_old_keys(self.next, older, {**older, "merge": self.head()}),
                         ["stage: review", "run: reviewer-code", "prompt: <header> Review round 2."])

    def test_the_removed_commands_get_the_usage_text(self):
        for name in ("sync-base", "resolve-check"):
            with self.subTest(name):
                res = self.job(name, JOB)
                self.assertEqual(res.returncode, 1)
                error, usage = res.stderr.split("\n", 1)
                self.assertEqual(error, f"job: bad arguments: {name} {JOB}")
                self.assertIn("Usage:\n  job queue", usage)
                self.assertNotIn(name, usage)

    def test_an_old_report_does_not_send_the_prose_writer_back(self):
        self.prose_round_two("STATUS: READY\n\n## Log\n### Round 1\nwritten\n")
        before = self.next()
        self.assertEqual(before[0], "stage: gate")
        self.write("resolver-1.md", "RESOLVED 1a2b3c4\n")
        self.assertEqual(self.next(), before)

    def test_an_old_report_is_listed_as_an_ordinary_file(self):
        self.approved()
        self.write("resolver-1.md", "RESOLVED 1a2b3c4\n")
        self.write("resolver-2.md", "BLOCKED: both sides changed the rule\n")
        files = {f["path"]: (f["group"], f["tone"]) for f in job_files(self.d.parent, JOB)["files"]}
        self.assertEqual([files[f"resolver-{k}.md"] for k in (1, 2)], [("Job", None)] * 2)


if __name__ == "__main__":
    unittest.main()
