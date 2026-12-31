"""Tests of `job owners`."""

import unittest

from tests.harness import Env
from tests.stage_env import BRANCH, JOB, PR


class OwnersTest(Env):
    """Prose ownership by the spec's `## Files`, through `job owners` and `advance`."""

    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md", "NEWS.md"])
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
        criteria = "1. [build] x works. Verify: run x\n"
        if files is not None and ("README.md" in files or "NEWS.md" in files):
            criteria += "2. [prose] README.md says x. Verify: read README.md\n"
        (self.d / "spec.md").write_text(text + "\n## Acceptance criteria\n" + criteria)

    def at_spec(self):
        self.write_job(stage="spec", branch=BRANCH, round=0, worktree=str(self.wt))

    def at_build(self, round=1, **fields):
        self.write_job(stage="build", branch=BRANCH, round=round, worktree=str(self.wt), round_head=self.head(),
                       owners={"prose": ["README.md"], "build": ["factory/bin/job"]}, **fields)
        self.write_records()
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
        """Round 1 through prose and a failed gate whose checks.log says log, then `advance build` into a fix pass."""
        self.at_build()
        self.build()
        self.ok("prose")
        (self.d / "prose.md").write_text("STATUS: READY\n\n## Log\n### Round 1\nchecked\n")
        self.ok("gate")
        (self.d / "round-1" / "checks.md").write_text(f"GATE: FAIL\nCOMMIT: {self.head()}\n")
        (self.d / "round-1" / "checks.log").write_text(log)
        self.ok("build")
        self.assertEqual(self.job_state()["round"], 1)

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
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt),
                       owners={"prose": ["README.md"], "build": ["factory/bin/job"]})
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

    def test_a_file_only_the_close_out_writes_is_refused_in_files_and_brief_add(self):
        self.set_config(prose_paths=["*.md"])
        for path in ("CHANGELOG.md", "docs/a/PLAN.md", "docs/a/DEVLOG.md"):
            with self.subTest(path):
                self.at_spec()
                self.spec(files=f"app.py\n{path}", brief=f"### {path}\n- facts")
                before = self.job_bytes(JOB)
                results = [self.job("owners", JOB), self.job("advance", JOB, "build")]
                self.assertEqual(self.job_bytes(JOB), before)
                self.at_build()
                before = self.job_bytes(JOB)
                results.append(self.brief_add(path))
                self.assertEqual(self.job_bytes(JOB), before)
                for res in results:
                    self.assertNotEqual(res.returncode, 0)
                    self.assertIn(f"{path}' is a file only `job close-out` writes", res.stderr)
                    self.assertIn("bookkeeping.md", res.stderr)

    def test_spec_docs_brief_must_match_the_prose_files(self):
        self.at_spec()
        before = self.job_bytes(JOB)
        for brief, missing, extra in ((None, "", ""), ("none", "README.md", ""),
                                      ("### README.md\n- a\n### NEWS.md\n- b", "", "NEWS.md"),
                                      ("### NEWS.md\n- b", "README.md", "NEWS.md")):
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

    def test_fix_pass_after_a_real_gate_failure_goes_to_gate_with_no_finding(self):
        self.after_real_gate_failure("app.py: test failed\n")
        self.build()
        self.refused("prose", "gate")
        self.ok("gate")

    def test_brief_add_appends_entries_and_adds_a_missed_prose_file(self):
        self.at_build()
        for path, fact in (("README.md", "the key is optional"), ("NEWS.md", "  a new subcommand  ")):
            res = self.brief_add(path, fact)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(len(res.stdout.splitlines()), 1)
        state = self.job_state()
        self.assertEqual(state["brief_add"], [{"round": 1, "path": "README.md", "fact": "the key is optional"},
                                              {"round": 1, "path": "NEWS.md", "fact": "a new subcommand"}])
        self.assertEqual(state["owners"]["prose"], ["README.md", "NEWS.md"])
        self.build()
        self.ok("prose")
        self.assertEqual(self.job_state()["prose"]["files"], ["README.md", "NEWS.md"])

    def test_brief_add_refuses_and_leaves_job_json_unchanged(self):
        self.set_config(prose_paths=["README.md", "NEWS.md", "docs/*.md"])
        self.at_build()
        cases = [("app.py", "a fact", "prose_paths"), ("docs/*.md", "a fact", "docs/*.md"),
                 ("my notes.md", "a fact", "my notes.md"), ("../README.md", "a fact", "../README.md"),
                 ("README.md", "  ", "empty"), ("README.md", "a\n### NEWS.md\n- round 1: b", "line break"),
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
        self.assertIn("step 34", res.stderr)
        self.assertEqual(self.job_bytes(JOB), before)

    def test_brief_add_md_lists_entries_by_file_in_first_entry_order(self):
        self.at_build()
        for path, fact in (("NEWS.md", "one"), ("README.md", "two"), ("NEWS.md", "three")):
            self.assertEqual(self.brief_add(path, fact).returncode, 0)
        self.build()
        self.ok("prose")
        self.assertEqual((self.d / "brief-add.md").read_text(),
                         "# Brief additions\n\n### NEWS.md\n- round 1: one\n- round 1: three\n\n"
                         "### README.md\n- round 1: two\n")

    def test_no_prose_owners_goes_to_gate_until_brief_add_adds_a_file(self):
        self.at_build()
        self.write_job(**{**self.job_state(), "owners": {"prose": [], "build": ["app.py"]}})
        self.build()
        self.refused("prose", "gate")
        self.ok("gate")
        self.write_job(**{**self.job_state(), "stage": "build"})
        self.assertEqual(self.brief_add("NEWS.md", "a new key").returncode, 0)
        self.refused("gate", "prose")
        self.ok("prose")
        self.assertEqual(self.job_state()["prose"]["files"], ["NEWS.md"])

    def test_round_two_before_any_prose_still_goes_to_prose(self):
        self.at_build(round=2)
        self.build()
        self.refused("gate", "prose")
        self.ok("prose")

    def test_writer_may_commit_a_file_brief_add_added(self):
        self.at_build()
        self.assertEqual(self.brief_add("NEWS.md", "a line").returncode, 0)
        self.build()
        self.ok("prose")
        self.commit(self.wt, {"NEWS.md": "# Changes\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        (self.d / "prose.md").write_text("STATUS: READY\n\n## Summary\n- done\n\n## Log\n### Round 1\nwrote it\n")
        self.ok("gate")

    def test_gate_failure_naming_a_prose_file_needs_no_brief_add(self):
        self.after_real_gate_failure("FAIL: README.md: line too long\n")
        self.build()
        self.ok("gate")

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

    def test_job_without_owners_is_refused_and_left_unchanged(self):
        self.write_job(stage="build", branch=BRANCH, round=1, worktree=str(self.wt), round_head=self.head())
        (self.d / "round-1").mkdir()
        self.build()
        self.refused("gate", "step 34", "reject it")


if __name__ == "__main__":
    unittest.main()
