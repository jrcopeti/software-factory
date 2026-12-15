import unittest

from tests.harness import Env, ParityMixin

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}
PR = {"number": 5, "url": "https://example.invalid/pull/5"}
OWNERS = {"prose": [], "build": ["app.py"]}
READ_ONLY_GH = (["pr", "list"], ["pr", "view"], ["issue", "view"])


class NextEnv(Env):
    """A job with a pushed branch and an open PR, set up in any stage."""

    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.add_issue(1, "Add dark mode to the app")
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.d = self.job_dir(JOB)

    # ---- states

    def at(self, stage, **fields):
        """A job in stage with a worktree whose one commit is pushed and an open PR."""
        self.wt = self.make_worktree(JOB, BRANCH)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        job = {"stage": stage, "branch": BRANCH, "round": 1, "worktree": str(self.wt), "agents": ROUTED,
               "round_head": self.git("rev-parse", "origin/main"), "owners": OWNERS, **fields}
        self.write_job(**job)
        for n in range(1, job["round"] + 1):
            (self.d / f"round-{n}").mkdir(exist_ok=True)

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def write(self, name, text):
        (self.d / name).write_text(text)

    def checks(self, gate, n=1):
        self.write(f"round-{n}/checks.md", f"GATE: {gate}\nCOMMIT: {self.head()}\n")
        self.write(f"round-{n}/checks.log", "app.py: test failed\n")

    def to_prose(self):
        self.at("build", owners={"prose": ["README.md"], "build": ["app.py"]})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertEqual(self.job("advance", JOB, "prose").returncode, 0)

    def review(self, r, text):
        self.write(f"round-1/review-{r}.md", text)

    # ---- the check

    def snapshot(self):
        files = {p.relative_to(self.d): p.read_bytes() for p in self.d.rglob("*") if p.is_file()}
        refs = self.git("for-each-ref", "--format=%(refname) %(objectname)", cwd=self.origin)
        return self.job_bytes(), files, refs, len(self.gh_calls())

    def assert_next(self, stage, run, prompt, advance=True):
        """next prints these lines and changes nothing; advance accepts the named stage when it is a move."""
        old = self.job_state()["stage"]
        job_json, files, refs, calls = self.snapshot()
        res = self.job("next", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.splitlines(), [f"stage: {stage}", f"run: {run}", f"prompt: {prompt}"])
        after = self.snapshot()
        self.assertEqual(after[0], job_json, "next changed job.json")
        self.assertEqual(after[1], files, "next wrote a file in the job folder")
        self.assertEqual(after[2], refs, "next moved an origin ref")
        for call in self.gh_calls()[calls:]:
            self.assertIn(call[:2], READ_ONLY_GH, f"next made a gh call that isn't read-only: {call}")
        if advance and stage != old:
            res = self.job("advance", JOB, stage)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.job_state()["stage"], stage)


class NextTest(NextEnv):
    """`job next` prints the stage, the run and the prompt, and changes nothing."""

    # ---- intake

    def test_intake_without_intake_md(self):
        self.write_job()
        self.assert_next("intake", "intake", "<header>")

    def test_intake_accept_unrouted(self):
        self.write_job()
        self.write_intake()
        self.assert_next("intake", f"factory/bin/route {JOB}", "none")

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

    def spec(self, brief="## Docs brief\nnone\n"):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n" + brief
                   + "\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")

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
        self.assert_next("build", "none", f"{JOB} has no owners in job.json: it was specced before step 34, "
                                          "so reject it and file the issue again")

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

    # ---- gate

    def test_gate_without_checks_md(self):
        self.at("gate", pr=5)
        self.assert_next("gate", f"factory/bin/gate {JOB}", "none")

    def test_gate_pass(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.assert_next("review", "reviewer-code, reviewer-adversarial", "<header> Review round 1.")

    def test_gate_fail_before_the_limit(self):
        self.at("gate", pr=5)
        self.checks("FAIL")
        self.assert_next("build", "builder", "<header> Build round 2. The gate failed: read round-1/checks.md "
                                             "and checks.log, fix it, push, and update build.md.")

    def test_gate_fail_at_the_limit(self):
        self.at("gate", pr=5, round=3)
        self.checks("FAIL", 3)
        self.assert_next("needs-human", "none", "none")

    def test_gate_with_an_unpushed_small_conflict_merge(self):
        self.at("gate", pr=5)
        self.checks("PASS")
        self.write_job(**{**self.job_state(), "small_conflict": {"base": "a", "head": "b", "files": ["app.py"],
                                                                 "lines": 2, "small_lines": 20}})
        self.assert_next("gate", "none", "the merge commit was gated but not pushed: report it and stop")

    # ---- review

    def test_review_missing_and_malformed(self):
        self.at("review", pr=5)
        self.review("code", "VERDICT: CHANGES\n\n## Findings\n1. fix it\n")
        self.assert_next("review", "reviewer-code, reviewer-adversarial",
                         "reviewer-code: Rewrite round-1/review-code.md: finding 1 has tag none, not [build] or "
                         "[prose]. reviewer-adversarial: Write round-1/review-adversarial.md now.")

    def test_review_all_pass(self):
        self.at("review", pr=5)
        for r in ("code", "adversarial"):
            self.review(r, "VERDICT: PASS\n")
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")

    def changes(self, n):
        self.at("review", pr=5, round=n)
        self.write(f"round-{n}/review-code.md", "VERDICT: CHANGES\n\n## Findings\n1. [build] fix it\n")
        self.write(f"round-{n}/review-adversarial.md", "VERDICT: PASS\n")

    def test_review_changes_before_the_limit(self):
        self.changes(1)
        self.assert_next("build", "builder", "<header> Build round 2. Round 1 reviews are in round-1/. Address "
                                             "every VERDICT: CHANGES, push, and update build.md for round 2.")

    def test_review_changes_at_the_limit(self):
        self.changes(3)
        self.assert_next("needs-human", "none", "none")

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

    def test_approved_with_a_small_conflict(self):
        self.at("approved", pr=5, small_conflict={"base": "a", "head": "b", "files": ["app.py"],
                                                  "lines": 2, "small_lines": 20})
        self.assert_next("approved", f"factory/bin/job resolve-check {JOB}", "none")

    def test_approved_without_a_small_conflict(self):
        self.at("approved", pr=5)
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


class ParityCheckTest(ParityMixin, NextEnv):
    def test_parity_fails_on_a_wrong_route(self):
        self.at("build", owners={"prose": ["README.md"], "build": ["app.py"]})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.patch_job('return "prose", "prose-writer", f"<header> Prose round {n}."',
                       'return "gate", f"factory/bin/gate {jid}", "none"')
        with self.assertRaises(AssertionError):
            self.job("advance", JOB, "prose")

    def review_without_owners(self, adversarial=None):
        """A review round with no owners, where review-adversarial.md is missing or is malformed with this text:
        review -> needs-human is exempt from the parity probes, so the escalation goes through."""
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
