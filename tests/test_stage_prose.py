"""Tests of the prose stage of `job next` and `job advance`."""

import unittest

from tests.stage_env import GATE, JOB, NO_OWNERS, NextEnv, RouteEnv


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


if __name__ == "__main__":
    unittest.main()
