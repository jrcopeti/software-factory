"""Tests of the spec stage of `job next` and `job advance`."""

import unittest

from tests.harness import Env
from tests.stage_env import BRANCH, JOB, NextEnv, RouteEnv
from tests.stage_env import ROUTED

BUILD = "1. [build] app.py works. Verify: run app.py\n"
PROSE = "2. [prose] README.md explains it. Verify: read README.md\n"


class SpecNextTest(NextEnv):
    """`job next` at the spec stage."""

    def test_spec_valid(self):
        self.spec()
        self.assert_next("build", "builder", "<header> Build round 1.")

    def test_spec_refused(self):
        self.spec(brief="")
        self.assert_next("spec", "spec-writer", "spec.md has no `## Docs brief` section: write `none` "
                                                "or one `### <path>` per prose file")

    def test_first_spec_writer_gets_the_header(self):
        self.write_job(agents=ROUTED)
        self.write_intake()
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "spec")
        self.assert_next("spec", "spec-writer", "<header>")

    def test_spec_with_untagged_criterion_gets_the_refusal(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n## Docs brief\nnone\n"
                              "\n## Acceptance criteria\n1. app.py works. Verify: run it\n")
        self.assert_next("spec", "spec-writer", "acceptance criterion 1 has tag none: "
                                                "start it with exactly [build] or [prose]")


class SpecRouteTest(RouteEnv):
    """`job advance` from the spec stage."""

    def test_spec_valid_goes_to_build(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n\n## Docs brief\nnone\n"
                              "\n## Acceptance criteria\n1. [build] app.py works. Verify: run it\n")
        self.assert_route("build", "builder")

    def test_spec_refused_stays_in_spec(self):
        self.at("spec", round=0)
        self.write("spec.md", "# Spec\n\n## Files\napp.py\n")
        self.assert_refused("spec", "spec-writer", {"build"})


class SpecCheckTest(Env):
    """`advance <id> build` from spec checks the acceptance criteria's tags, `Verify:` clauses and prose owners."""

    def setUp(self):
        super().setUp()
        self.set_config(prose_paths=["README.md"])
        self.wt = self.make_worktree(JOB, BRANCH)
        self.write_job(stage="spec", branch=BRANCH, round=0, worktree=str(self.wt))

    def spec(self, criteria, files="README.md\napp.py", brief="### README.md\n- facts"):
        (self.job_dir(JOB) / "spec.md").write_text(
            f"# Spec\n\n## Files\n{files}\n\n## Docs brief\n{brief}\n\n## Acceptance criteria\n{criteria}\n"
            "## Out of scope\n- x\n")

    def refused(self, *words):
        before = self.job_bytes(JOB)
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        for w in words:
            self.assertIn(w, res.stderr)
        self.assertEqual(self.job_bytes(JOB), before)
        self.assertEqual(self.job_state()["stage"], "spec")
        return res

    def test_missing_spec_is_refused(self):
        self.refused("next picks spec, not build")

    def test_criterion_with_no_tag_is_refused(self):
        self.spec(BUILD + "2. README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "tag none")

    def test_wrong_case_tag_is_refused(self):
        self.spec(BUILD + "2. [Prose] README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "[Prose]")

    def test_unknown_tag_is_refused(self):
        self.spec("1. [docs] README.md explains it. Verify: read README.md\n" + PROSE)
        self.refused("criterion 1", "[docs]")

    def test_tag_with_spaces_is_named(self):
        self.spec(BUILD + "2. [ prose] README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "[ prose]")
        self.spec(BUILD + "2. [prose docs] README.md explains it. Verify: read README.md\n")
        self.refused("criterion 2", "[prose docs]")

    def test_prose_criterion_without_prose_files_is_refused(self):
        self.spec(BUILD + PROSE, files="app.py", brief="none")
        self.refused("criterion 2", "[build]", "`## Files` and the Docs brief")

    def test_prose_files_without_prose_criterion_are_refused(self):
        self.spec(BUILD)
        self.refused("README.md", "[prose]")

    def test_criterion_without_verify_is_refused(self):
        self.spec(BUILD + "2. [prose] README.md explains it\n   and it reads well.\n")
        self.refused("criterion 2", "Verify:")

    def test_empty_criteria_are_refused(self):
        self.spec("")
        self.refused("no numbered criterion")

    def test_verify_on_a_wrapped_line_counts_and_fenced_lines_are_not_items(self):
        self.spec(BUILD + "2. [prose] README.md shows the output:\n   ```\n3. not an item\n   ```\n"
                  "   Verify: read README.md\n")
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_criterion_after_a_fenced_heading_is_checked(self):
        self.spec(BUILD + "2. [prose] README.md has this heading:\n   ```\n## Install\n   ```\n   Verify: read README.md\n"
                  "3. [docs] no verify\n")
        self.refused("criterion 3", "[docs]")

    def test_spec_meeting_every_rule_advances_and_saves_owners(self):
        self.spec(BUILD + PROSE)
        res = self.job("advance", JOB, "build")
        self.assertEqual(res.returncode, 0, res.stderr)
        state = self.job_state()
        self.assertEqual(state["stage"], "build")
        self.assertEqual(state["owners"], {"prose": ["README.md"], "build": ["app.py"]})


if __name__ == "__main__":
    unittest.main()
