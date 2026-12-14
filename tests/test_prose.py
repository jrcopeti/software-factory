import json
import re
import sys
import unittest
from pathlib import Path

from tests import test_resolve
from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"

PR = {"number": 5, "url": "https://example.invalid/pull/5"}


class ProseTest(Env):
    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.wt = self.make_worktree(JOB, BRANCH)
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt),
                       round_head=self.head())
        self.round_dir = self.job_dir(JOB) / "round-1"
        self.round_dir.mkdir()

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def push(self):
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def build(self, files, status="READY", brief="none"):
        """A builder round: commit and push files, then write build.md with this Docs brief (None for no section)."""
        self.commit(self.wt, files)
        self.push()
        self.write_build(status, brief)

    def write_build(self, status="READY", brief="none"):
        text = f"STATUS: {status}\n\n# Build\n"
        if brief is not None:
            text += f"\n## Docs brief\n{brief}\n"
        (self.job_dir(JOB) / "build.md").write_text(text + "\n## Log\nRound 1\n")
        return text

    def brief(self, *paths):
        return "\n".join(f"### {p}\n- state the facts" for p in paths)

    def advance(self, stage):
        return self.job("advance", JOB, stage)

    def stage(self):
        return self.job_state()["stage"]

    def to_prose(self):
        self.build({"app.py": "x = 1\n"}, brief=self.brief("README.md"))
        self.assertEqual(self.advance("prose").returncode, 0)

    def write_prose(self, status="READY", log=None):
        """prose.md with a `### Round <n>` Log entry for each round in log, by default the job's round."""
        rounds = log or [self.job_state()["round"]]
        entries = "".join(f"### Round {n}\nchecked\n" for n in rounds)
        (self.job_dir(JOB) / "prose.md").write_text(f"STATUS: {status}\n\n## Summary\n- done\n\n## Log\n{entries}")

    def spec(self, criteria):
        (self.job_dir(JOB) / "spec.md").write_text(f"# Spec\n\n## Acceptance criteria\n{criteria}\n\n## Out of scope\n- x\n")

    def test_builder_commit_changing_prose_is_refused_at_gate(self):
        self.build({"README.md": "# Hi\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertIn("Docs brief", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_builder_commit_changing_prose_is_refused_at_prose_too(self):
        self.build({"README.md": "# Hi\n"}, brief=self.brief("README.md"))
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_brief_naming_a_file_goes_through_prose(self):
        self.build({"app.py": "x = 1\n"}, brief=self.brief("README.md"))
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertIn("prose", res.stderr)
        self.assertEqual(self.stage(), "build")
        res = self.advance("prose")
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["prose"], {"head": self.head(), "files": ["README.md"], "mode": "brief"})
        self.assertEqual(state["pr"], 5)
        self.commit(self.wt, {"README.md": "# Hello\n"})
        self.push()
        self.write_prose()
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")

    def test_brief_headings_may_use_backticks_and_keep_their_order(self):
        self.set_config(prose_paths=["README.md", "GUIDE.md"])
        self.build({"app.py": "x = 1\n"}, brief="### `GUIDE.md`\n- a\n\n### README.md\n- b\n\n### GUIDE.md\n- c")
        self.assertEqual(self.advance("prose").returncode, 0)
        self.assertEqual(self.job_state()["prose"]["files"], ["GUIDE.md", "README.md"])

    def test_brief_naming_a_non_prose_path_is_refused_at_prose(self):
        self.build({"app.py": "x = 1\n"}, brief=self.brief("README.md", "app.py"))
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("app.py", res.stderr)
        self.assertNotIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_code_only_round_with_brief_none_or_no_brief_goes_to_gate(self):
        self.build({"app.py": "x = 1\n"}, brief="none")
        self.assertNotEqual(self.advance("prose").returncode, 0)
        self.assertEqual(self.stage(), "build")
        self.assertEqual(self.advance("gate").returncode, 0)
        self.assertEqual(self.stage(), "gate")

    def test_code_only_round_with_no_brief_section_goes_to_gate(self):
        self.build({"app.py": "x = 1\n"}, brief=None)
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("gate", res.stderr)
        self.assertEqual(self.advance("gate").returncode, 0)
        self.assertEqual(self.stage(), "gate")

    def test_empty_brief_and_h2_heading_brief_are_refused(self):
        self.build({"app.py": "x = 1\n"})
        for brief in ("", "## README.md\n- facts"):
            self.write_build(brief=brief)
            self.assertNotEqual(self.advance("gate").returncode, 0, brief)

    def test_malformed_brief_is_refused_at_gate_and_prose(self):
        self.build({"app.py": "x = 1\n"}, brief="Update the README with the new key.")
        for stage in ("gate", "prose"):
            res = self.advance(stage)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("### <path>", res.stderr)
            self.assertEqual(self.stage(), "build")

    def test_writer_commit_outside_prose_files_is_refused(self):
        self.set_config(prose_paths=["README.md", "GUIDE.md"])
        self.build({"app.py": "x = 1\n"}, brief=self.brief("README.md"))
        self.assertEqual(self.advance("prose").returncode, 0)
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
        """Round 1 through prose: the writer commits and pushes README.md, prose -> gate, the gate fails, back to build."""
        self.to_prose()
        self.commit(self.wt, {"README.md": "# Hello\n"})
        self.push()
        self.write_prose()
        self.assertEqual(self.advance("gate").returncode, 0)
        (self.round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        self.assertEqual(self.advance("build").returncode, 0)
        self.assertEqual(self.job_state()["round_head"], self.head())

    def test_round_two_with_only_code_goes_straight_to_gate(self):
        self.writer_commits_then_gate_fails()
        self.build({"app.py": "x = 2\n"})
        res = self.advance("gate")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.stage(), "gate")

    def test_round_two_builder_edit_to_the_writers_file_is_still_refused(self):
        self.writer_commits_then_gate_fails()
        self.build({"app.py": "x = 2\n", "README.md": "# Mine\n"})
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_near_miss_docs_brief_heading_is_refused_at_gate_and_prose(self):
        self.build({"app.py": "x = 1\n"})
        for heading in ("## Docs brief ", "## docs brief", "## Docs brief (round 2)", "## DOCS BRIEF\r"):
            text = f"STATUS: READY\n\n{heading}\n{self.brief('README.md')}\n\n## Log\nx\n"
            (self.job_dir(JOB) / "build.md").write_bytes(text.replace("\n", "\r\n" if heading.endswith("\r") else "\n").encode())
            for stage in ("gate", "prose"):
                res = self.advance(stage)
                self.assertNotEqual(res.returncode, 0, heading)
                self.assertIn("## Docs brief", res.stderr)
                self.assertEqual(self.stage(), "build")

    def test_bad_brief_paths_are_refused_and_named(self):
        self.build({"app.py": "x = 1\n"})
        for bad in ("docs/*.md", "READ?E.md", "[a].md", "docs\\a.md", "./README.md", "/README.md", "../README.md", "a/../README.md",
                    "docs//a.md", "docs/./a.md", "docs/../x.md", "docs/"):
            self.write_build(brief=self.brief(bad))
            for stage in ("gate", "prose"):
                res = self.advance(stage)
                self.assertNotEqual(res.returncode, 0, bad)
                self.assertIn(repr(bad), res.stderr)
                self.assertEqual(self.stage(), "build")

    def test_a_double_dot_inside_a_file_name_is_a_legal_path(self):
        self.set_config(prose_paths=["docs/*.md"])
        self.build({"app.py": "x = 1\n"}, brief=self.brief("docs/v1..2.md"))
        res = self.advance("gate")
        self.assertNotIn("can never match", res.stderr)
        self.assertIn("names docs/v1..2.md", res.stderr)
        res = self.advance("prose")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["prose"]["files"], ["docs/v1..2.md"])

    def test_none_in_backticks_or_any_case_is_accepted(self):
        for i, brief in enumerate(("`none`", "None", "NONE", "none\n")):
            self.build({"app.py": f"x = {i}\n"}, brief=brief)
            res = self.advance("gate")
            self.assertEqual(res.returncode, 0, (brief, res.stderr))
            self.write_job_stage_back()

    def write_job_stage_back(self):
        state = self.job_state()
        state["stage"] = "build"
        (self.job_dir(JOB) / "job.json").write_text(json.dumps(state))

    def test_none_with_trailing_text_or_a_heading_is_refused_at_gate_and_prose(self):
        self.build({"app.py": "x = 1\n"})
        for brief in ("none.", "none - nothing to document", "none\n### README.md\n- facts", "`none`.\n"):
            self.write_build(brief=brief)
            for stage in ("gate", "prose"):
                res = self.advance(stage)
                self.assertNotEqual(res.returncode, 0, (brief, stage))
                self.assertEqual(self.stage(), "build")

    def test_prose_merged_in_from_the_base_is_not_the_rounds(self):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"README.md": "# base change\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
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
        self.commit(self.wt, {"README.md": "# mine\n"})
        self.push()
        self.write_build()
        self.assertNotEqual(self.advance("gate").returncode, 0)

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

    def test_a_rename_out_of_a_prose_path_counts(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"README.md": "# Hi\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "origin/main", cwd=self.wt)
        self.push()
        state = self.job_state()
        state["round_head"] = self.head()
        (self.job_dir(JOB) / "job.json").write_text(json.dumps(state))
        self.git("mv", "README.md", "docs.md", cwd=self.wt)
        self.git("commit", "-q", "-m", "rename", cwd=self.wt)
        self.push()
        self.write_build(brief=self.brief("README.md"))
        res = self.advance("prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md", res.stderr)
        self.assertEqual(self.stage(), "build")

    def test_blocked_writer_escalates(self):
        self.to_prose()
        (self.job_dir(JOB) / "prose.md").write_text("STATUS: BLOCKED\n\n## Blocked\nCan't reword the table.\n")
        res = self.advance("needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        decision = (self.job_dir(JOB) / "decision.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"))
        self.assertIn("Can't reword the table.", decision)
        self.assertTrue(any(c[:2] == ["issue", "edit"] and "--add-label" in c for c in self.gh_calls()))

    def test_done_writer_cannot_escalate(self):
        self.to_prose()
        self.write_prose()
        self.assertNotEqual(self.advance("needs-human").returncode, 0)
        self.assertEqual(self.stage(), "prose")

    def test_prose_md_stays_in_place_across_two_prose_rounds(self):
        self.to_prose()
        self.write_prose(log=[1])
        self.assertEqual(self.advance("gate").returncode, 0)
        (self.round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        self.assertEqual(self.advance("build").returncode, 0)
        self.build({"app.py": "x = 3\n"}, brief=self.brief("README.md"))
        self.assertEqual(self.advance("prose").returncode, 0)
        self.assertTrue((self.job_dir(JOB) / "prose.md").exists())
        self.assertEqual(sorted(p.name for p in self.job_dir(JOB).glob("prose*.md")), ["prose.md"])
        res = self.advance("gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("### Round 2", res.stderr)
        self.assertEqual(self.stage(), "prose")
        self.write_prose(log=[1, 2])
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
        self.write_job(stage="approved", branch=BRANCH, round=1, pr=5, worktree=str(self.wt))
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


class ProseConflictTest(Env):
    """The small-conflict path, with the setup borrowed from ResolveTest so that class doesn't run twice."""
    ResolveTest = test_resolve.ResolveTest

    def setUp(self):
        super().setUp()
        self.push_to_main(test_resolve.SEED)

    push_to_main = ResolveTest.push_to_main
    at_job = ResolveTest.at_job
    tip = ResolveTest.tip
    at_small_conflict = ResolveTest.at_small_conflict
    resolve = ResolveTest.resolve
    at_prose_conflict = ResolveTest.at_prose_conflict

    def test_small_conflict_fix_on_a_prose_path_still_enters_prose(self):
        self.at_prose_conflict()
        res = self.job("resolve-check", test_resolve.JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "prose")
        self.assertEqual(state["prose"]["files"], ["notes.txt"])

    def writer_round(self, wt, files, ticks=""):
        """The conflict round's writer: commit files (none for no commit), push, write prose.md with these ticks."""
        if files:
            self.commit(wt, files)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{test_resolve.BRANCH}", cwd=wt)
        (self.job_dir(test_resolve.JOB) / "prose.md").write_text(
            f"STATUS: READY\n\n## Summary\n- done\n\n## Acceptance criteria\n{ticks}\n\n"
            f"## Log\n### Round {self.job_state()['round']}\nchecked\n")

    def test_writer_commit_on_the_conflicted_prose_file_passes(self):
        wt = self.at_prose_conflict()
        self.assertEqual(self.job("resolve-check", test_resolve.JOB).returncode, 0)
        self.writer_round(wt, {"notes.txt": "a\nmine\ntheirs\nreworded\n"})
        res = self.job("advance", test_resolve.JOB, "gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_writer_commit_on_another_prose_file_is_refused(self):
        self.set_config(prose_paths=["notes.txt", "other.txt"])
        wt = self.at_small_conflict()
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n"})
        self.assertEqual(self.job("resolve-check", test_resolve.JOB).returncode, 0)
        self.writer_round(wt, {"other.txt": "y\n"})
        res = self.job("advance", test_resolve.JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("outside prose.files", res.stderr)
        self.assertIn("other.txt", res.stderr)

    def test_a_mixed_conflict_records_only_the_prose_file(self):
        self.set_config(prose_paths=["notes.txt"])
        wt = self.at_job({"notes.txt": "a\nmine\n", "other.txt": "x\nmine\n"})
        self.push_to_main({"notes.txt": "a\ntheirs\n", "other.txt": "x\ntheirs\n"})
        self.assertEqual(self.job("sync-base", test_resolve.JOB).returncode, 3)
        self.resolve(wt, {"notes.txt": "a\nmine\ntheirs\n", "other.txt": "x\nmine\ntheirs\n"})
        res = self.job("resolve-check", test_resolve.JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["prose"]["files"], ["notes.txt"])

    def test_prose_to_gate_in_conflict_mode_needs_every_prose_criterion_ticked(self):
        wt = self.at_prose_conflict()
        (self.job_dir(test_resolve.JOB) / "spec.md").write_text(
            "# Spec\n\n## Acceptance criteria\n1. [build] it works\n2. [prose] notes.txt reads well\n")
        self.assertEqual(self.job("resolve-check", test_resolve.JOB).returncode, 0)
        self.assertEqual(self.job_state()["prose"]["mode"], "conflict")
        self.writer_round(wt, None, "2. [ ] [prose] notes.txt reads well")
        res = self.job("advance", test_resolve.JOB, "gate")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("criteria 2 unticked", res.stderr)
        self.assertEqual(self.job_state()["stage"], "prose")
        self.writer_round(wt, None, "2. [x] [prose] notes.txt reads well: reread it")
        res = self.job("advance", test_resolve.JOB, "gate")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_conflict_mode_does_not_carry_over_to_a_later_brief_round(self):
        wt = self.at_prose_conflict()
        self.assertEqual(self.job("resolve-check", test_resolve.JOB).returncode, 0)
        self.assertEqual(self.job_state()["prose"]["mode"], "conflict")
        self.writer_round(wt, None)
        self.assertEqual(self.job("advance", test_resolve.JOB, "gate").returncode, 0)
        round_dir = self.job_dir(test_resolve.JOB) / f"round-{self.job_state()['round']}"
        round_dir.mkdir(exist_ok=True)
        head = self.git("rev-parse", "HEAD", cwd=wt)
        (round_dir / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {head}\n")
        self.assertEqual(self.job("advance", test_resolve.JOB, "build").returncode, 0)
        self.commit(wt, {"app.py": "x = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{test_resolve.BRANCH}", cwd=wt)
        (self.job_dir(test_resolve.JOB) / "build.md").write_text(
            "STATUS: READY\n\n# Build\n\n## Docs brief\n### notes.txt\n- state the facts\n\n## Log\nx\n")
        res = self.job("advance", test_resolve.JOB, "prose")
        self.assertEqual(res.returncode, 0, res.stderr)
        prose = self.job_state()["prose"]
        self.assertEqual(prose["mode"], "brief")
        self.assertNotEqual(prose["head"], self.job_state()["small_conflict"]["merge"])


class OwnersTest(Env):
    """Prose ownership by the spec's `## Files`, through `job owners` and `advance`."""

    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md", "CHANGELOG.md"])
        self.wt = self.make_worktree(JOB, BRANCH)
        self.fixtures["pr_list"] = [PR]
        self.save_fixtures()
        self.set_pr(5)
        self.d = self.job_dir(JOB)

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.wt)

    def spec(self, files="README.md\nfactory/bin/job", brief="### README.md\n- facts"):
        text = "# Spec\n"
        if files is not None:
            text += f"\n## Files\n{files}\n"
        if brief is not None:
            text += f"\n## Docs brief\n{brief}\n"
        (self.d / "spec.md").write_text(text + "\n## Acceptance criteria\n1. x\n")

    def at_spec(self):
        self.write_job(stage="spec", branch=BRANCH, round=0, worktree=str(self.wt))

    def at_build(self, round=1, **fields):
        self.write_job(stage="build", branch=BRANCH, round=round, worktree=str(self.wt), round_head=self.head(),
                       owners={"prose": ["README.md"], "build": ["factory/bin/job"]}, **fields)
        for n in range(1, round + 1):
            (self.d / f"round-{n}").mkdir(exist_ok=True)

    def build(self):
        self.commits = getattr(self, "commits", 0) + 1
        self.commit(self.wt, {"app.py": f"x = {self.commits}\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        (self.d / "build.md").write_text("STATUS: READY\n\n# Build\n\n## Log\nx\n")

    def brief_add(self, path, fact="a fact"):
        return self.job("brief-add", JOB, path, fact)

    def advance(self, stage):
        return self.job("advance", JOB, stage)

    def stage(self):
        return self.job_state()["stage"]

    def ok(self, stage):
        res = self.advance(stage)
        self.assertEqual(res.returncode, 0, res.stderr)

    def refused(self, stage, *words):
        before = self.job_bytes(JOB)
        res = self.advance(stage)
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        for w in words:
            self.assertIn(w, res.stderr)
        self.assertEqual(self.job_bytes(JOB), before)
        self.assertEqual(self.stage(), "build")
        return res

    def after_first_prose(self):
        """Round 1 through prose, then round 2 in build."""
        self.at_build()
        self.build()
        self.ok("prose")
        self.write_job(**{**self.job_state(), "round": 2, "stage": "build"})
        (self.d / "round-2").mkdir()

    def after_real_gate_failure(self, log):
        """Round 1 through prose and a failed gate whose checks.log says log, then `advance build` into round 2."""
        self.at_build()
        self.build()
        self.ok("prose")
        (self.d / "prose.md").write_text("STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.ok("gate")
        (self.d / "round-1" / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        (self.d / "round-1" / "checks.log").write_text(log)
        self.ok("build")
        self.assertEqual(self.job_state()["round"], 2)

    def test_owners_sorts_files_and_prints_them(self):
        self.at_spec()
        self.spec(files="- `README.md`\nfactory/bin/job\nREADME.md")
        res = self.job("owners", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.splitlines(), ["prose: README.md", "build: factory/bin/job"])
        self.assertEqual(self.job_state()["owners"], {"prose": ["README.md"], "build": ["factory/bin/job"]})
        self.spec(files="app.py")
        self.assertIn("prose: none", self.job("owners", JOB).stdout)

    def test_owners_refuses_outside_spec_and_leaves_job_json(self):
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt))
        self.spec()
        before = self.job_bytes(JOB)
        self.assertNotEqual(self.job("owners", JOB).returncode, 0)
        self.assertEqual(self.job_bytes(JOB), before)

    def test_bad_files_sections_are_refused(self):
        self.at_spec()
        before = self.job_bytes(JOB)
        for files, word in ((None, "## Files"), ("", "empty"), ("app/*.py", "app/*.py"), ("a\\b.py", "a\\\\b.py"),
                            ("../x.py", "../x.py"), ("a//b.py", "a//b.py")):
            self.spec(files=files, brief="none")
            for cmd in (("owners", JOB), ("advance", JOB, "build")):
                res = self.job(*cmd)
                self.assertNotEqual(res.returncode, 0, (files, cmd))
                self.assertIn(word, res.stderr)
                self.assertEqual(self.job_bytes(JOB), before)

    def test_spec_docs_brief_must_match_the_prose_files(self):
        self.at_spec()
        before = self.job_bytes(JOB)
        for brief, missing, extra in ((None, "", ""), ("none", "README.md", ""),
                                      ("### README.md\n- a\n### CHANGELOG.md\n- b", "", "CHANGELOG.md"),
                                      ("### CHANGELOG.md\n- b", "README.md", "CHANGELOG.md")):
            self.spec(brief=brief)
            res = self.advance("build")
            self.assertNotEqual(res.returncode, 0, brief)
            if missing:
                self.assertIn(f"missing from the Docs brief: {missing}", res.stderr)
            if extra:
                self.assertIn(f"not prose files in `## Files`: {extra}", res.stderr)
            self.assertEqual(self.job_bytes(JOB), before)
            self.assertEqual(self.stage(), "spec")
        self.spec(files="app.py", brief="### README.md\n- a")
        self.assertIn("README.md", self.advance("build").stderr)
        self.spec(files="app.py", brief="`none`")
        self.ok("build")
        self.assertEqual(self.job_state()["owners"], {"prose": [], "build": ["app.py"]})

    def test_matching_spec_advances_and_saves_owners(self):
        self.at_spec()
        self.spec()
        self.ok("build")
        state = self.job_state()
        self.assertEqual(state["stage"], "build")
        self.assertEqual(state["owners"], {"prose": ["README.md"], "build": ["factory/bin/job"]})

    def test_round_one_goes_to_prose_with_no_brief_add(self):
        self.at_build()
        self.build()
        self.refused("gate", "prose")
        self.ok("prose")
        state = self.job_state()
        self.assertEqual(state["prose"]["files"], ["README.md"])
        self.assertNotIn("brief_add", state)
        self.assertEqual((self.d / "brief-add.md").read_text(), "# Brief additions\n\nnone\n")

    def test_round_two_after_a_real_gate_failure_goes_to_prose_with_no_finding(self):
        self.after_real_gate_failure("app.py: test failed\n")
        self.build()
        self.refused("gate", "prose")
        self.ok("prose")
        self.assertEqual(self.job_state()["prose"]["files"], ["README.md"])

    def test_brief_add_appends_entries_and_adds_a_missed_prose_file(self):
        self.at_build()
        for path, fact in (("README.md", "the key is optional"), ("CHANGELOG.md", "  a new subcommand  ")):
            res = self.brief_add(path, fact)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(len(res.stdout.splitlines()), 1)
        state = self.job_state()
        self.assertEqual(state["brief_add"], [{"round": 1, "path": "README.md", "fact": "the key is optional"},
                                              {"round": 1, "path": "CHANGELOG.md", "fact": "a new subcommand"}])
        self.assertEqual(state["owners"]["prose"], ["README.md", "CHANGELOG.md"])
        self.build()
        self.ok("prose")
        self.assertEqual(self.job_state()["prose"]["files"], ["README.md", "CHANGELOG.md"])

    def test_brief_add_refuses_and_leaves_job_json_unchanged(self):
        self.set_config(prose_paths=["README.md", "CHANGELOG.md", "docs/*.md"])
        self.at_build()
        cases = [("app.py", "a fact", "prose_paths"), ("docs/*.md", "a fact", "docs/*.md"),
                 ("my notes.md", "a fact", "my notes.md"), ("../README.md", "a fact", "../README.md"),
                 ("README.md", "  ", "empty"), ("README.md", "a\n### CHANGELOG.md\n- round 1: b", "line break"),
                 ("README.md", "a\rb", "line break"), ("docs/a\nb.md", "a fact", "whitespace"),
                 ("docs/a\rb.md", "a fact", "whitespace")]
        for path, fact, word in cases:
            before = self.job_bytes(JOB)
            res = self.brief_add(path, fact)
            self.assertNotEqual(res.returncode, 0, path)
            self.assertNotIn("Traceback", res.stderr)
            self.assertIn(word, res.stderr)
            self.assertEqual(self.job_bytes(JOB), before)
        self.write_job(**{**self.job_state(), "stage": "prose"})
        before = self.job_bytes(JOB)
        res = self.brief_add("README.md")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("only in build", res.stderr)
        self.assertEqual(self.job_bytes(JOB), before)
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt), round_head=self.head())
        before = self.job_bytes(JOB)
        res = self.brief_add("README.md")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("no owners", res.stderr)
        self.assertEqual(self.job_bytes(JOB), before)

    def test_brief_add_md_lists_entries_by_file_in_first_entry_order(self):
        self.at_build()
        for path, fact in (("CHANGELOG.md", "one"), ("README.md", "two"), ("CHANGELOG.md", "three")):
            self.assertEqual(self.brief_add(path, fact).returncode, 0)
        self.build()
        self.ok("prose")
        self.assertEqual((self.d / "brief-add.md").read_text(),
                         "# Brief additions\n\n### CHANGELOG.md\n- round 1: one\n- round 1: three\n\n"
                         "### README.md\n- round 1: two\n")

    def test_no_prose_owners_goes_to_gate_until_brief_add_adds_a_file(self):
        self.at_build()
        self.write_job(**{**self.job_state(), "owners": {"prose": [], "build": ["app.py"]}})
        self.build()
        self.refused("prose", "gate")
        self.ok("gate")
        self.write_job(**{**self.job_state(), "stage": "build"})
        self.assertEqual(self.brief_add("CHANGELOG.md", "a new key").returncode, 0)
        self.refused("gate", "prose")
        self.ok("prose")
        self.assertEqual(self.job_state()["prose"]["files"], ["CHANGELOG.md"])

    def test_round_two_before_any_prose_still_goes_to_prose(self):
        self.at_build(round=2)
        self.build()
        self.refused("gate", "prose")
        self.ok("prose")

    def test_writer_may_commit_a_file_brief_add_added(self):
        self.at_build()
        self.assertEqual(self.brief_add("CHANGELOG.md", "a line").returncode, 0)
        self.build()
        self.ok("prose")
        self.commit(self.wt, {"CHANGELOG.md": "# Changes\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        (self.d / "prose.md").write_text("STATUS: READY\n\n## Summary\n- done\n\n## Log\n### Round 1\nwrote it\n")
        self.ok("gate")

    def test_real_gate_failure_naming_a_prose_file_needs_a_brief_add_this_round(self):
        self.after_real_gate_failure("FAIL: README.md: line too long\n")
        self.build()
        for stage in ("gate", "prose"):
            self.refused(stage, "README.md", "brief-add")
        self.assertEqual(self.brief_add("README.md", "the link check fails on the long line").returncode, 0)
        self.refused("gate", "prose")
        self.ok("prose")

    def test_a_brief_add_from_an_earlier_round_does_not_cover_a_gate_failure(self):
        self.at_build()
        self.assertEqual(self.brief_add("README.md", "round one fact").returncode, 0)
        self.build()
        self.ok("prose")
        self.write_job(**{**self.job_state(), "round": 2, "stage": "build"})
        (self.d / "round-2").mkdir()
        (self.d / "round-1" / "checks.md").write_text("GATE: FAIL\nCOMMIT: x\n")
        (self.d / "round-1" / "checks.log").write_text("README.md: line too long\n")
        self.build()
        self.refused("prose", "README.md", "brief-add")

    def test_a_longer_path_needs_no_brief_add(self):
        self.after_real_gate_failure("templates/README.md and README.md.bak and xREADME.md\n")
        self.build()
        self.ok("prose")

    def test_passed_gate_or_a_failure_naming_no_prose_file_needs_no_brief_add(self):
        self.after_first_prose()
        self.build()
        for gate, log in (("PASS", "README.md: line too long\n"), ("FAIL", "app.py: test failed\n")):
            (self.d / "round-1" / "checks.md").write_text(f"GATE: {gate}\nCOMMIT: x\n")
            (self.d / "round-1" / "checks.log").write_text(log)
            self.ok("prose")
            self.write_job(**{**self.job_state(), "stage": "build"})

    def test_gate_failure_in_checks_md_only_needs_a_brief_add(self):
        self.after_first_prose()
        (self.d / "round-1" / "checks.md").write_text("GATE: FAIL\nCOMMIT: x\n\nleak in README.md\n")
        (self.d / "round-1" / "checks.log").write_text("ok\n")
        self.build()
        self.refused("prose", "README.md", "brief-add")

    def test_gate_failure_without_a_log_is_refused(self):
        self.after_first_prose()
        (self.d / "round-1" / "checks.md").write_text("GATE: FAIL\nCOMMIT: x\n")
        self.build()
        for stage in ("gate", "prose"):
            self.refused(stage, "checks.log is missing")

    def test_entry_for_another_file_does_not_cover_a_gate_failure(self):
        self.after_first_prose()
        (self.d / "round-1" / "checks.md").write_text("GATE: FAIL\nCOMMIT: x\n")
        (self.d / "round-1" / "checks.log").write_text("README.md: line too long\n")
        self.build()
        self.assertEqual(self.brief_add("CHANGELOG.md", "fix it").returncode, 0)
        res = self.refused("prose", "README.md")
        self.assertIn("brief-add 001-add-dark-mode README.md", res.stderr)

    def test_leftover_docs_brief_line_is_refused(self):
        self.at_build()
        self.build()
        for heading in ("## Docs brief addendum", "## Docs brief", "## Docs brief:", "## Docs briefs"):
            (self.d / "build.md").write_text(f"STATUS: READY\n\n{heading}\nnone\n\n## Log\nx\n")
            for stage in ("gate", "prose"):
                res = self.refused(stage, repr(heading))
                self.assertIn("brief-add", res.stderr)

    def test_files_line_with_an_annotation_is_refused(self):
        self.at_spec()
        self.spec(files="README.md (new section)", brief="none")
        res = self.job("owners", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("README.md (new section)", res.stderr)

    def test_files_section_skips_fences_and_refuses_none(self):
        self.at_spec()
        self.spec(files="```\nREADME.md\n```")
        self.assertEqual(self.job("owners", JOB).returncode, 0)
        before = self.job_bytes(JOB)
        for files in ("none", "(none)", "- none", "a\tb.py"):
            self.spec(files=files, brief="none")
            res = self.job("owners", JOB)
            self.assertNotEqual(res.returncode, 0, files)
            self.assertIn(repr(files.removeprefix("- ")), res.stderr)
            self.assertEqual(self.job_bytes(JOB), before)

    def test_malformed_owners_or_brief_add_is_refused(self):
        self.after_first_prose()
        self.build()
        good = self.job_state()
        for fields in ({"owners": {}}, {"owners": None}, {"owners": {"prose": "README.md", "build": []}},
                       {"brief_add": "x"}, {"brief_add": None}, {"brief_add": {}}, {"brief_add": [["README.md", "a"]]},
                       {"brief_add": [{"round": "1", "path": "README.md", "fact": "a"}]},
                       {"brief_add": [{"round": 1, "path": "README.md"}]}):
            self.write_job(**{**good, **fields})
            for stage in ("gate", "prose"):
                self.refused(stage, "job.json")

    def test_old_docs_brief_still_allows_a_space_in_a_path(self):
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt), round_head=self.head())
        (self.d / "round-1").mkdir()
        self.build()
        (self.d / "build.md").write_text("STATUS: READY\n\n## Docs brief\n### my notes.md\n- facts\n")
        res = self.refused("gate", "my notes.md")
        self.assertNotIn("can never match", res.stderr)

    def test_job_without_owners_keeps_the_build_md_docs_brief(self):
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt), round_head=self.head())
        (self.d / "round-1").mkdir()
        self.commit(self.wt, {"app.py": "x = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        (self.d / "build.md").write_text("STATUS: READY\n\n## Docs brief\n### README.md\n- facts\n")
        self.refused("gate", "README.md")
        self.ok("prose")
        self.assertEqual(self.job_state()["prose"]["files"], ["README.md"])
        self.assertFalse((self.d / "brief-add.md").exists())
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt), round_head=self.head())
        (self.d / "build.md").write_text("STATUS: READY\n\n## Docs brief\nnone\n")
        self.ok("gate")
        state = self.job_state()
        self.assertNotIn("owners", state)
        self.assertNotIn("brief_add", state)


class ProseStatusWordsTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_writer_and_skill_name_ready_and_blocked_not_done(self):
        skill = (self.ROOT / ".claude" / "skills" / "factory" / "SKILL.md").read_text()
        [listing] = [l for l in skill.splitlines() if "/prose.md" in l]
        branch = re.search(r"\*\*prose\.\*\*.*?\n\*\*gate\.\*\*", skill, re.S).group(0)
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        for text in (writer, listing, branch):
            self.assertIn("STATUS: READY", text)
            self.assertIn("STATUS: BLOCKED" if text is not listing else "BLOCKED", text)
            self.assertNotIn("STATUS: " + "DONE", text)

    def test_builder_writes_a_docs_brief_and_never_edits_prose(self):
        builder = (self.ROOT / ".claude" / "agents" / "builder.md").read_text()
        self.assertIn('<main checkout>/factory/bin/job brief-add <job-id> <path> "<fact>"', builder)
        self.assertNotIn("## Docs brief addendum", builder)
        self.assertRegex(builder, r"Never create, edit, delete or rename a file that matches `prose_paths`")
        self.assertRegex(builder, r"finish with `STATUS: READY` while `checks.sh` fails")
        self.assertIn("every failure belongs to a `[prose]` acceptance criterion", builder)
        self.assertIn("names each failing check and the `[prose]` criterion it\nbelongs to", builder)

    def test_writer_runs_checks_and_blocks_on_an_unsupported_brief_item(self):
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        self.assertIn("Run `bash <main checkout>/factory/checks.sh`", writer)
        self.assertRegex(writer, r"`STATUS: READY` only when it passes")
        self.assertRegex(writer, r"can't be supported by either brief, the spec or the code, write\s+`STATUS: BLOCKED`")
        self.assertEqual(writer.count("Reword only that text"), 1)
        brief_mode, conflict_mode = writer.split("### Conflict mode")
        self.assertNotIn("Reword only that text", brief_mode)
        self.assertIn("Reword only that text", conflict_mode)
        self.assertIn("`prose.mode`", writer)


class ProsePreflightTest(Env):
    def preflight(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        return res, res.stdout.splitlines()

    def test_a_missing_model_key_fails_and_names_the_writer(self):
        config = json.loads((self.repo / "factory" / "config.json").read_text())
        config["models"].pop("prose-writer")
        self.set_config(models=config["models"])
        _, lines = self.preflight()
        [line] = [l for l in lines if "a model in config.json for each agent" in l]
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertIn("prose-writer", line)

    def test_humanizer_is_checked_only_with_prose_paths(self):
        self.set_config(prose_paths=["README.md"])
        res, lines = self.preflight()
        [line] = [l for l in lines if "skill humanizer" in l]
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertEqual(res.returncode, 1)
        skill = self.tmp / ".agents" / "skills" / "humanizer" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: humanizer\n---\n")
        [line] = [l for l in self.preflight()[1] if "skill humanizer" in l]
        self.assertTrue(line.startswith("ok"), line)
        for paths in ([], None):
            skill.unlink()
            if paths is None:
                config = json.loads((self.repo / "factory" / "config.json").read_text())
                config.pop("prose_paths")
                (self.repo / "factory" / "config.json").write_text(json.dumps(config))
            else:
                self.set_config(prose_paths=paths)
            self.assertEqual([l for l in self.preflight()[1] if "skill humanizer" in l], [])
            skill.write_text("---\nname: humanizer\n---\n")
