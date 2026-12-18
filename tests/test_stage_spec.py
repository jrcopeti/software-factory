"""Tests of the spec stage of `job next` and `job advance`."""

import unittest

from tests.stage_env import NextEnv, RouteEnv


class SpecNextTest(NextEnv):
    """`job next` at the spec stage."""

    def test_spec_valid(self):
        self.spec()
        self.assert_next("build", "builder", "<header> Build round 1.")

    def test_spec_refused(self):
        self.spec(brief="")
        self.assert_next("spec", "spec-writer", "spec.md has no `## Docs brief` section: write `none` "
                                                "or one `### <path>` per prose file")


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


if __name__ == "__main__":
    unittest.main()
