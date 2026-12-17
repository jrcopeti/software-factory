import json
import os
import unittest
from datetime import datetime
from pathlib import Path

from tests.harness import TRANSITIONS, Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}
PR = {"number": 5, "url": "https://example.invalid/pull/5"}
OWNERS = {"prose": [], "build": ["app.py"]}
READ_ONLY_GH = (["pr", "list"], ["pr", "view"], ["issue", "view"])
NO_OWNERS = f"{JOB} has no owners in job.json: it was specced before step 34, so reject it and file the issue again"
PROSE_OWNERS = {"prose": ["README.md"], "build": ["app.py"]}
GATE = f"factory/bin/gate {JOB}"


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

    def past_max_fix_passes(self):
        """A job in gate whose fix passes are used up, with a failed gate on a new commit."""
        self.set_config(max_fix_passes=1)
        self.at("gate", pr=5, fix={"head": self.git("rev-parse", "origin/main"), "passes": 1, "rerun": []})
        self.checks("FAIL")

    def to_prose(self):
        self.at("build", owners={"prose": ["README.md"], "build": ["app.py"]})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.assertEqual(self.job("advance", JOB, "prose").returncode, 0)

    def review(self, r, text):
        self.write(f"round-1/review-{r}.md", text)

    def drop_owners(self):
        state = self.job_state()
        state.pop("owners")
        self.write_job(**state)

    def ok(self, *args, stdin=None):
        res = self.job(*args, stdin=stdin)
        self.assertEqual(res.returncode, 0, res.stderr)

    def prose_round_two(self, prose_md):
        """A job in prose round 1 with an open PR and this prose.md."""
        self.to_prose()
        self.write_job(**{**self.job_state(), "pr": 5})
        self.write("prose.md", prose_md)

    def push(self, files):
        """A commit on the worktree, pushed."""
        self.commit(self.wt, files)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def assert_fails(self, text):
        """next exits non-zero with text in its error and prints no route."""
        res = self.job("next", JOB)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        self.assertIn(text, res.stderr)
        self.assertNotIn("stage:", res.stdout)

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

    def small_conflict(self, **fields):
        """An approved job whose recorded small conflict starts at the worktree's real HEAD."""
        self.set_config(conflicts={"small_lines": 20, "model": "resolver-model"})
        self.at("approved", pr=5)
        sc = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20, **fields}
        self.write_job(**{**self.job_state(), "small_conflict": sc})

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


class RouteTableTest(NextEnv):
    """ADR 9's route table: `job advance` takes the stage `job next` picks, refuses every other one, and logs the move."""

    def events(self):
        path = self.d / "events.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def assert_route(self, stage, run):
        """next names stage and run; each other target is refused with job.json unchanged and no event;
        `advance <id>` takes stage and logs exactly one event for it."""
        old = self.job_state()["stage"]
        self.assert_refused(stage, run, TRANSITIONS[old] - {stage})
        before = self.events()
        self.ok("advance", JOB)
        state = self.job_state()
        self.assertEqual(state["stage"], stage)
        new = self.events()[len(before):]
        self.assertEqual(len(new), 1, new)
        self.assertEqual(set(new[0]), {"at", "kind", "from", "to", "round"})
        self.assertEqual([new[0][k] for k in ("kind", "from", "to", "round")], ["advance", old, stage, state["round"]])
        self.assertRegex(new[0]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z$")

    def assert_refused(self, stage, run, targets):
        """next names stage and run, and advance refuses each of targets with job.json unchanged and no event."""
        lines = self.job("next", JOB).stdout.splitlines()
        self.assertEqual(lines[:2], [f"stage: {stage}", f"run: {run}"])
        for other in sorted(targets):
            with self.subTest(refused=other):
                before, events = self.job_bytes(), self.events()
                res = self.job("advance", JOB, other)
                self.assertNotEqual(res.returncode, 0, f"next picks {stage}, but advance took {other}")
                self.assertIn(f"stage: {stage}", res.stderr)
                self.assertEqual(self.job_bytes(), before)
                self.assertEqual(self.events(), events)

    def reviewed(self, code, n=1, owners=PROSE_OWNERS):
        """A review round n where review-code.md says code and review-adversarial.md passes, and the prose-writer
        last ran in round 1 when the job has prose files."""
        prose = {"prose": {"head": "0" * 40, "files": owners["prose"], "mode": "brief", "round": 1, "briefed": 0}}
        self.at("review", pr=5, round=n, owners=owners, **(prose if owners["prose"] else {}))
        self.write(f"round-{n}/review-code.md", code)
        self.write(f"round-{n}/review-adversarial.md", "VERDICT: PASS\n")

    def ready_build(self, n):
        """The builder's round n: a pushed commit and a READY build.md."""
        self.push({"app.py": f"x = {n}0\n"})
        self.write("build.md", "STATUS: READY\n\n# Build\n")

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

    def stages(self):
        return [e["to"] for e in self.events()]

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

    def feedback_round(self, prose_ran=True):
        """Round 1 blocked at build, after the prose-writer ran in it or before, the owner's feedback, and a READY
        build in round 2."""
        self.at("build", pr=5, owners=PROSE_OWNERS)
        if prose_ran:
            self.write_job(**{**self.job_state(), "prose": {"head": self.head(), "files": ["README.md"],
                                                            "mode": "brief", "round": 1, "briefed": 0}})
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Use dark grey.\n")
        self.ready_build(2)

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

    def assert_unblocked_only_by_feedback(self, n):
        """A needs-human job with feedback-1.md older than its move there: advance build is refused, job feedback works."""
        self.write("feedback-1.md", "# Feedback 1\n\nold\n")
        old = self.events()[-1]["at"]
        os.utime(self.d / "feedback-1.md", (0, 0))
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"job feedback {JOB}", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.events()[-1]["at"], old)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_next("build", "builder", f"<header> Build round {n + 1}. The user gave feedback: read "
                                             f"feedback-2.md and address it, push, and update build.md for round {n + 1}.")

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

    def assert_feedback_runs_the_approver_again(self, stage, decision):
        """A job in stage with this decision.md, sent back with feedback: the decision is set aside and the
        approver runs after the next round passes review."""
        self.at(stage, pr=5)
        self.write("decision.md", decision)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.d / "decision-1.md").read_text(), decision)
        self.assertFalse((self.d / "decision.md").exists())
        self.ready_build(2)
        self.ok("advance", JOB)
        self.checks("PASS", 2)
        self.ok("advance", JOB)
        self.write("round-2/review-code.md", "VERDICT: PASS\n")
        self.write("round-2/review-adversarial.md", "VERDICT: PASS\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "gate", "review", "approve"])
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 2.")

    def test_feedback_on_an_escalated_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_feedback_on_an_approved_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("approved", "APPROVE\n\nFine.\n")

    def assert_a_failed_feedback_keeps_the_decision(self, stage, decision):
        """A job in stage whose feedback move fails on gh keeps decision.md, so job feedback can be retried."""
        self.at(stage, pr=5)
        self.write("decision.md", decision)
        self.fixtures["fail"] = [["issue", "edit"]]
        self.save_fixtures()
        res = self.job("feedback", JOB, stdin="Go on.\n")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], stage)
        self.assertEqual((self.d / "decision.md").read_text(), decision)
        self.fixtures["fail"] = []
        self.save_fixtures()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual((self.d / "decision-1.md").read_text(), decision)
        self.assertFalse((self.d / "decision.md").exists())

    def test_a_failed_feedback_on_an_approved_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_escalated_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def refuse_feedback_on_save(self):
        """Runs job feedback with an events.jsonl that can't be appended, so save refuses the move."""
        events = self.d / "events.jsonl"
        events.write_text("")
        os.chmod(events, 0o444)
        try:
            res = self.job("feedback", JOB, stdin="Go on.\n")
        finally:
            os.chmod(events, 0o644)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("could not log the move to events.jsonl", res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")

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
