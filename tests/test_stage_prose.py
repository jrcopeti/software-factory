"""Tests of the prose stage of `job next` and `job advance`."""

import json
import unittest

from tests.harness import Env
from tests.leak_env import LeakBase
from tests.stage_env import BRANCH, GATE, JOB, NO_OWNERS, PR, PROSE_ONLY, NextEnv, RouteEnv


class ProseNextTest(NextEnv):
    """`job next` at the prose stage."""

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


class ProseRouteTest(RouteEnv):
    """`job advance` from the prose stage."""

    def test_prose_ready_goes_to_gate(self):
        self.to_prose()
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.assert_route("gate", GATE)

    def test_prose_blocked_goes_to_needs_human(self):
        self.to_prose()
        self.write("prose.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.assert_route("needs-human", "none")

    def test_a_review_round_that_begins_at_a_failed_gate_tells_the_writer(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [prose] README.md fix it\n", n=2)
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 2\nchecked\n")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.set_checks(1)  # the main checkout's checks change, and the gate runs again on the same commit
        self.assertEqual(self.gate(JOB).returncode, 1)
        self.ok("advance", JOB, "prose")
        self.assertEqual(list(self.d.glob("feedback-*.md")), [])
        self.assert_next("prose", "prose-writer",
                         "<header> Prose round 3. The gate failed on the commit this round began at: read "
                         "round-2/checks.md and checks.log, and fix what is yours to fix.")


class ProseTitleTest(LeakBase, RouteEnv):
    """A prose-only job whose PR title, the first line of its spec, a check refuses."""

    def ready(self, title):
        """A prose-only job ready for gate, with this spec title and no PR."""
        self.set_scanners()
        self.at("prose", owners=PROSE_ONLY, prose={"head": self.git("rev-parse", "origin/main"),
                                                   "files": ["README.md", "app.py"], "mode": "brief", "round": 1,
                                                   "briefed": 0})
        self.fixtures["pr_list"] = []
        self.save_fixtures()
        self.write("spec.md", f"# {title}\n\n## Acceptance criteria\n1. [prose] says so\n")
        self.write("prose.md", "STATUS: READY\n\n## Acceptance criteria\n1. [x] [prose] says so: it does\n\n"
                               "## Log\n### Round 1\nchecked\n")

    def creates(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "create"]]

    def assert_escalated(self, *words):
        """advance sends the job to needs-human with no PR; returns the comment posted on the issue and what advance
        printed on stderr."""
        res = self.job("advance", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual((state["stage"], state["pr"], self.creates()), ("needs-human", None, []))
        self.assertEqual(self.stages(), ["needs-human"])
        (comment,) = [c[-1] for c in self.gh_calls() if c[:3] == ["issue", "comment", "1"]]
        self.assertIn(["issue", "edit", "1", "--add-label", "factory:needs-human"], self.gh_calls())
        for word in (*words, "first line of the job's `spec.md`"):
            self.assertIn(word, comment)
        return comment, res.stderr

    def test_a_copied_title_goes_to_needs_human_and_only_the_local_output_names_the_file(self):
        self.ready(f"Docs {self.secret}")
        comment, printed = self.assert_escalated("the PR title copies a brain file")
        self.assertNotIn("idea", comment)
        self.assertNotIn(self.run_words[0], comment)
        self.assertIn("notes/idea.md", printed)

    def test_a_scanner_that_refuses_goes_to_needs_human_without_its_output(self):
        self.ready("Dark mode docs")
        self.set_scanners(gitleaks=1)
        comment, printed = self.assert_escalated("gitleaks refused the PR title")
        self.assertNotIn("gitleaks output", comment)
        self.assertIn("gitleaks output", printed)

    def test_a_marker_in_the_title_goes_to_needs_human(self):
        self.ready("Docs gitleaks:allow")
        self.assert_escalated("the PR title has a gitleaks:allow marker")

    def test_a_new_title_after_untagged_feedback_runs_prose_again_and_opens_the_pr(self):
        self.ready(f"Docs {self.secret}")
        self.assert_escalated()
        self.write("spec.md", "# Dark mode docs\n\n## Acceptance criteria\n1. [prose] says so\n")
        self.ok("feedback", JOB, stdin="The title is changed.\n")
        self.write("build.md", "STATUS: READY\n\n# Build\n\n## Log\n### Round 2\nchecked\n\n"
                               "## No change\nThe owner changed the title.\n")
        self.ok("advance", JOB, "prose")
        self.write("prose.md", "STATUS: READY\n\n## Acceptance criteria\n1. [x] [prose] says so: it does\n\n"
                               "## Log\n### Round 2\nchecked\n")
        self.ok("advance", JOB, "gate")
        self.assertEqual([c[-2] for c in self.creates()], ["--title=Dark mode docs"])

    def test_a_check_that_cannot_run_leaves_the_job_in_prose(self):
        for name in ("scanner", "brain"):
            with self.subTest(missing=name):
                if name == "scanner":
                    self.ready("Dark mode docs")
                    (self.repo / ".githooks" / "private-values").unlink()
                else:
                    self.set_brain("~/nowhere")
                res = self.job("advance", JOB)
                self.assertEqual(res.returncode, 1, res.stdout)
                self.assertIn("could not run", res.stderr)
                self.assertNotIn("Traceback", res.stderr)
                self.assertEqual((self.job_state()["stage"], self.creates()), ("prose", []))
                self.assertFalse((self.d / "decision-1.md").exists())


class ProseTest(Env):
    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.wt = self.make_worktree(JOB, BRANCH)
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt),
                       round_head=self.head(), owners={"prose": [], "build": ["app.py"]})
        self.write_records()
        self.round_dir = self.job_dir(JOB) / "round-1"
        self.round_dir.mkdir()

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def push(self):
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def build(self, files, status="READY"):
        """A builder round: commit and push files, then write build.md."""
        self.commit(self.wt, files)
        self.push()
        self.write_build(status)

    def write_build(self, status="READY"):
        text = f"STATUS: {status}\n\n# Build\n"
        (self.job_dir(JOB) / "build.md").write_text(text + "\n## Log\nRound 1\n")
        return text

    def own_prose(self):
        """The spec named README.md, so owners.prose holds it."""
        self.write_job(**{**self.job_state(), "owners": {"prose": ["README.md"], "build": ["app.py"]}})

    def fail_gate(self):
        """Round 1's gate fails on a check that names no prose file."""
        (self.round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        (self.round_dir / "checks.log").write_text("app.py: test failed\n")

    def advance(self, stage):
        return self.job("advance", JOB, stage)

    def stage(self):
        return self.job_state()["stage"]

    def to_prose(self):
        self.own_prose()
        self.build({"app.py": "x = 1\n"})
        self.assertEqual(self.advance("prose").returncode, 0)

    def write_prose(self, status="READY", log=None):
        """prose.md with a `### Round <n>` Log entry for each round in log, by default the job's round."""
        rounds = log or [self.job_state()["round"]]
        entries = "".join(f"### Round {n}\nchecked\n" for n in rounds)
        (self.job_dir(JOB) / "prose.md").write_text(f"STATUS: {status}\n\n## Summary\n- done\n\n## Log\n{entries}")

    def spec(self, criteria):
        (self.job_dir(JOB) / "spec.md").write_text(f"# Spec\n\n## Acceptance criteria\n{criteria}\n\n## Out of scope\n- x\n")

    def prose_only(self):
        """A prose-only job in prose with no PR open or recorded and no commit on the base."""
        self.write_job(**{**self.job_state(), "owners": PROSE_ONLY})
        (self.job_dir(JOB) / "spec.md").write_text("# Dark mode docs\n\n## Acceptance criteria\n1. [prose] says so\n")
        self.fixtures["pr_list"] = []
        self.save_fixtures()
        self.write_build()
        res = self.advance("prose")
        self.assertEqual(res.returncode, 0, res.stderr)

    def write_ticked_prose(self):
        self.write_prose()
        path = self.job_dir(JOB) / "prose.md"
        path.write_text(path.read_text() + "\n## Acceptance criteria\n1. [x] [prose] says so: it does\n")

    def creates(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "create"]]

    def test_prose_to_gate_opens_the_draft_pr_of_a_prose_only_job(self):
        self.set_scanners()
        self.prose_only()
        self.commit(self.wt, {"README.md": "# Dark mode\n"})
        self.push()
        self.write_ticked_prose()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.creates(), [["pr", "create", "--draft", "--base", "main", "--head", BRANCH,
                                           "--title=Dark mode docs", "--body=Closes #1"]])
        state = self.job_state()
        self.assertEqual((state["stage"], state["pr"], state["pr_url"]), ("gate", 6, "https://example.invalid/pull/6"))

    def test_prose_to_gate_with_a_pr_recorded_opens_none(self):
        self.to_prose()
        self.write_prose()
        self.assertEqual(self.advance("gate").returncode, 0)
        self.assertEqual(self.creates(), [])
        self.assertEqual(self.job_state()["pr"], 5)

    def test_prose_to_gate_with_a_pr_recorded_asks_gh_nothing(self):
        self.to_prose()
        self.fixtures["pr_list"] = []
        self.save_fixtures()
        self.write_prose()
        calls = len(self.gh_calls())
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual([c for c in self.gh_calls()[calls:] if c[0] == "pr"], [])
        self.assertEqual((self.job_state()["pr"], self.job_state()["pr_url"]), (PR["number"], PR["url"]))

    def test_prose_to_gate_records_the_open_pr_and_opens_none(self):
        self.to_prose()
        self.write_job(**{**self.job_state(), "pr": None, "pr_url": None})
        self.write_prose()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.creates(), [])
        self.assertEqual((self.job_state()["pr"], self.job_state()["pr_url"]), (PR["number"], PR["url"]))

    def test_prose_to_gate_with_two_open_prs_is_refused(self):
        self.to_prose()
        self.write_job(**{**self.job_state(), "pr": None, "pr_url": None})
        self.fixtures["pr_list"] = [PR, {"number": 7, "url": "https://example.invalid/pull/7"}]
        self.save_fixtures()
        self.write_prose()
        res = self.advance("gate")
        self.assertIn(f"expected one open PR from {BRANCH}, found 2", res.stderr)
        self.assertEqual((self.stage(), self.job_state()["pr"], self.creates()), ("prose", None, []))

    def test_prose_to_gate_with_no_spec_title_opens_no_pr(self):
        self.prose_only()
        (self.job_dir(JOB) / "spec.md").write_text("Dark mode docs\n\n## Acceptance criteria\n1. [prose] says so\n")
        self.commit(self.wt, {"README.md": "# Dark mode\n"})
        self.push()
        self.write_ticked_prose()
        res = self.advance("gate")
        self.assertIn("spec.md's first line is 'Dark mode docs', not a `# ` title", res.stderr)
        self.assertEqual((self.stage(), self.job_state()["pr"], self.creates()), ("prose", None, []))

    def test_prose_with_no_commit_on_the_base_goes_back_to_the_writer(self):
        self.prose_only()
        self.write_ticked_prose()
        refusal = (f"{BRANCH} has no commits on top of origin/main: commit and push the prose files, "
                   "or write STATUS: BLOCKED in prose.md when there is nothing to change")
        res = self.job("next", JOB)
        self.assertEqual(res.stdout.splitlines(), ["stage: prose", "run: prose-writer", f"prompt: {refusal}"])
        self.assertEqual(self.creates(), [])
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(refusal, res.stderr)
        self.assertEqual(self.stage(), "prose")

    def test_builder_commit_changing_prose_is_refused_at_gate(self):
        self.build({"README.md": "# Hi\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertIn("brief-add", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_builder_commit_changing_prose_is_refused_at_prose_too(self):
        self.own_prose()
        self.build({"README.md": "# Hi\n"})
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_writer_commit_outside_prose_files_is_refused(self):
        self.set_config(prose_paths=["README.md", "GUIDE.md"])
        self.to_prose()
        self.commit(self.wt, {"README.md": "# Hello\n", "GUIDE.md": "# Guide\n"})
        self.push()
        self.write_prose()
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("GUIDE.md", res.stderr)
        self.assertNotIn("README.md", res.stderr.split(":")[-1])
        self.assertEqual(self.stage(), "prose")

    def test_writer_with_no_commits_may_go_to_gate_once_pushed(self):
        self.to_prose()
        self.write_prose()
        self.assertEqual(self.advance("gate").returncode, 0)

    def test_writer_must_be_done_clean_and_pushed(self):
        self.to_prose()
        self.write_prose("BLOCKED")
        self.assertNotEqual(self.advance("gate").returncode, 0)
        self.write_prose()
        self.commit(self.wt, {"README.md": "# Hello\n"})
        res = self.advance("gate")
        self.assertIn("isn't pushed", res.stderr)
        self.assertEqual(self.stage(), "prose")

    def writer_commits_then_gate_fails(self):
        """Round 1 through prose: the writer commits and pushes README.md, prose -> gate, the gate fails, a build fix pass."""
        self.to_prose()
        self.commit(self.wt, {"README.md": "# Hello\n"})
        self.push()
        self.write_prose()
        self.assertEqual(self.advance("gate").returncode, 0)
        self.fail_gate()
        self.assertEqual(self.advance("build").returncode, 0)
        state = self.job_state()
        self.assertEqual((state["round"], state["fix"]["head"]), (1, self.head()))

    def test_fix_pass_with_only_code_goes_to_gate(self):
        self.writer_commits_then_gate_fails()
        self.build({"app.py": "x = 2\n"})
        self.assertNotEqual(self.advance("prose").returncode, 0)
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")

    def test_fix_pass_builder_edit_to_the_writers_file_is_still_refused(self):
        self.writer_commits_then_gate_fails()
        self.build({"app.py": "x = 2\n", "README.md": "# Mine\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def start_round_here(self):
        """The round begins at HEAD, as after `job sync-base` and feedback."""
        state = self.job_state()
        state["round_head"] = self.head()
        (self.job_dir(JOB) / "job.json").write_text(json.dumps(state))

    def test_prose_merged_in_from_the_base_is_not_the_rounds(self):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.start_round_here()
        self.commit(self.wt, {"app.py": "x = 2\n"})
        self.push()
        self.write_build()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_base_moving_on_after_the_merge_changes_nothing(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.start_round_here()
        self.commit(self.wt, {"app.py": "x = 2\n"})
        self.push()
        self.commit(seed, {"README.md": "# base change 2\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.write_build()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_builder_edit_after_a_base_merge_still_counts(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.start_round_here()
        self.commit(self.wt, {"README.md": "# mine\n"})
        self.push()
        self.write_build()
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("change prose files (README.md)", res.stderr)

    def test_builders_own_side_branch_merge_still_counts(self):
        self.git("checkout", "-q", "-b", "side", cwd=self.wt)
        self.commit(self.wt, {"README.md": "# mine\n"})
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-ff", "--no-edit", "side", cwd=self.wt)
        self.push()
        self.write_build()
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)

    def test_builders_own_side_branch_merge_is_not_a_base_merge(self):
        self.git("checkout", "-q", "-b", "side", cwd=self.wt)
        self.commit(self.wt, {"side.py": "y = 1\n"})
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-ff", "--no-edit", "side", cwd=self.wt)
        self.push()
        self.write_build()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_rename_out_of_a_prose_path_counts(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# Hi\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "origin/main", cwd=self.wt)
        self.push()
        self.start_round_here()
        self.git("mv", "README.md", "docs.md", cwd=self.wt)
        self.git("commit", "-q", "-m", "rename", cwd=self.wt)
        self.push()
        self.write_build()
        self.own_prose()
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_blocked_writer_escalates(self):
        self.to_prose()
        (self.job_dir(JOB) / "prose.md").write_text("STATUS: BLOCKED\n\n## Blocked\nCan't reword the table.\n")
        res = self.advance("needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("Can't reword the table.", decision)
        self.assertTrue(any(c[:2] == ["issue", "edit"] and "--add-label" in c for c in self.gh_calls()))

    def test_done_writer_cannot_escalate(self):
        self.to_prose()
        self.write_prose()
        self.assertNotEqual(self.advance("needs-human").returncode, 0)
        self.assertEqual(self.stage(), "prose")

    def test_prose_md_stays_in_place_across_two_prose_runs(self):
        self.to_prose()
        self.write_prose(log=[1])
        self.assertEqual(self.advance("gate").returncode, 0)
        self.fail_gate()
        self.assertEqual(self.advance("build").returncode, 0)
        self.build({"app.py": "x = 3\n"})
        self.assertEqual(self.job("brief-add", JOB, "README.md", "a new flag").returncode, 0)
        self.assertEqual(self.advance("prose").returncode, 0)
        self.assertTrue((self.job_dir(JOB) / "prose.md").exists())
        self.assertEqual(sorted(p.name for p in self.job_dir(JOB).glob("prose*.md")), ["prose.md"])
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Prose round 1.", res.stderr)
        self.assertEqual(self.stage(), "prose")
        self.write_prose(log=[1])
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.job_dir(JOB) / "prose-1.md").exists())

    def test_prose_to_gate_in_brief_mode_needs_every_prose_criterion_ticked(self):
        self.to_prose()
        self.spec("1. [build] app.py works\n2. [prose] README.md says so\n3. [prose] README.md links it")
        for criteria, left in (("", "2, 3"), ("2. [x] [prose] says so: ok\n3. [ ] [prose] links it", "3"),
                               ("2. [x] [prose] a: ok\n3. [x] [prose] b: ok\n3. [ ] [prose] b", "3"),
                               ("2. [x] [build] a: ok\n3. [x] [prose] b: ok", "2")):
            self.write_prose()
            path = self.job_dir(JOB) / "prose.md"
            path.write_text(path.read_text() + f"\n## Acceptance criteria\n{criteria}\n")
            res = self.advance("gate")
            self.assertNotEqual(res.returncode, 0, criteria)
            self.assertIn(f"criteria {left} unticked", res.stderr)
            self.assertEqual(self.stage(), "prose")
        path.write_text(path.read_text().replace("2. [x] [build]", "2. [X] [prose]"))
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_build_to_gate_needs_every_build_criterion_ticked_but_needs_human_never(self):
        self.spec("1. [build] app.py works\n2. [prose] README.md says so")
        self.build({"app.py": "x = 1\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("criteria 1 unticked", res.stderr)
        self.assertEqual(self.stage(), "build")
        path = self.job_dir(JOB) / "build.md"
        text = path.read_text()
        path.write_text(text + "\n## Acceptance criteria\n1. [ ] [build] app.py works\n")
        self.assertIn("criteria 1 unticked", self.advance("gate").stderr)
        path.write_text(text.replace("STATUS: READY", "STATUS: BLOCKED")
                        + "\n## Acceptance criteria\n1. [ ] [build] app.py works\n\n## Blocked\nstuck\n")
        res = self.advance("needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "needs-human")

    def test_ticked_build_criteria_go_to_gate(self):
        self.spec("1. [build] app.py works\n2. [prose] README.md says so")
        self.build({"app.py": "x = 1\n"})
        path = self.job_dir(JOB) / "build.md"
        path.write_text(path.read_text() + "\n## Acceptance criteria\n  1. [x] [build] app.py works: ran it\n")
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_job_without_round_head_uses_the_merge_base(self):
        state = self.job_state()
        state.pop("round_head")
        (self.job_dir(JOB) / "job.json").write_text(json.dumps(state))
        self.build({"README.md": "# Hi\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)

    def test_approved_job_cannot_go_to_prose_without_resolve_check(self):
        self.write_job(stage="approved", branch=BRANCH, round=1, pr=5, worktree=str(self.wt),
                       owners={"prose": ["README.md"], "build": ["app.py"]})
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.stage(), "approved")

    def test_config_without_the_key_skips_the_stage(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("prose_paths")
        path.write_text(json.dumps(config))
        self.build({"README.md": "# Hi\n"})
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")

    def test_config_with_only_the_old_key_skips_the_stage(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("prose_paths")
        config["public_" + "prose_paths"] = ["README.md"]
        path.write_text(json.dumps(config))
        self.build({"README.md": "# Hi\n"})
        self.assertNotEqual(self.advance("prose").returncode, 0)
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")


if __name__ == "__main__":
    unittest.main()
