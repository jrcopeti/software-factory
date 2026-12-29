"""Tests of the approve stage of `job next` and `job advance`."""

import json
import sys
import unittest

from tests.harness import Env
from tests.stage_env import ADVERSARIAL_PASS, BRANCH, JOB, NextEnv, RouteEnv


class ApproveNextTest(NextEnv):
    """`job next` at the approve stage."""

    def test_approve_approve(self):
        self.at("approve", pr=5)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.assert_next("approved", "none", "none")

    def test_approve_approve_with_an_escalate_path(self):
        self.at("approve", pr=5)
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.assert_next("approve", "approver", "Rewrite decision-1.md as ESCALATE, naming .claude/x.md: "
                                                "they match protected_paths or escalate_paths.")

    def test_approve_escalate(self):
        self.at("approve", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_next("needs-human", "none", "none")

    def test_approve_without_a_decision(self):
        self.at("approve", pr=5)
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 1.")


class RoundDecisionTest(RouteEnv):
    """Each round's approver writes its own decision-<round>.md, and an earlier round's file never counts."""

    def test_an_earlier_rounds_decision_does_not_count(self):
        self.at("approve", pr=5)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.ready_build(2)
        self.ok("advance", JOB)
        self.checks("PASS", 2)
        self.ok("advance", JOB)
        self.write("round-2/review-code.md", "VERDICT: PASS\n")
        self.write("round-2/review-adversarial.md", ADVERSARIAL_PASS)
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["approved", "build", "gate", "review", "approve"])
        self.assert_next("approve", "approver", "<header> PR: #5. Final round: 2.")
        self.write("decision-2.md", "APPROVE\n\nStill fine.\n")
        self.assert_route("approved", "none")
        self.assertEqual(sorted(p.name for p in self.d.glob("decision*.md")), ["decision-1.md", "decision-2.md"])

    def at_round_two(self, decision):
        """A job in approve at round 2 whose round 1 approved, with this decision-2.md."""
        self.at("approve", pr=5, round=2)
        self.write("decision-1.md", "APPROVE\n\nRound one.\n")
        self.write("decision-2.md", decision)

    def posted(self):
        return [c[-1].split("\n", 1)[1] for c in self.gh_calls() if c[:3] == ["pr", "comment", "5"]]

    def test_approved_posts_the_rounds_decision(self):
        self.at_round_two("APPROVE\n\n## Why\nRound two.\n")
        self.assert_route("approved", "none")
        self.assertEqual(self.posted(), ["### Factory: approved, the owner merges\n\n## Why\nRound two."])

    def test_needs_human_posts_the_rounds_decision(self):
        self.at_round_two("ESCALATE\n\n## Why\nThe owner decides.\n")
        self.assert_route("needs-human", "none")
        self.assertEqual(self.posted(), ["### Factory: needs a human\n\n## Why\nThe owner decides."])

    def test_an_approve_with_an_escalate_path_is_rewritten(self):
        self.at_round_two("APPROVE\n\nFine.\n")
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.assert_next("approve", "approver", "Rewrite decision-2.md as ESCALATE, naming .claude/x.md: "
                                                "they match protected_paths or escalate_paths.")
        res = self.job("advance", JOB, "approved")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(".claude/x.md", res.stderr)


class ApproveRouteTest(RouteEnv):
    """`job advance` from the approve stage."""

    def test_approve_approve_goes_to_approved(self):
        self.at("approve", pr=5)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.assert_route("approved", "none")

    def test_approve_escalate_goes_to_needs_human(self):
        self.at("approve", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.assert_route("needs-human", "none")


class RoundLimitTest(RouteEnv):
    """The approve stage of a job that reached the round limit with a CHANGES review."""

    LIMIT = "Round limit reached with CHANGES from: code."

    def at_the_limit(self, decision=None):
        self.changes(3)
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "approve")
        if decision:
            self.write("decision-3.md", decision)

    def test_no_decision_gives_the_round_limit_prompt(self):
        self.at_the_limit()
        self.assert_next("approve", "approver", f"<header> PR: #5. Final round: 3. {self.LIMIT}")

    def test_an_approve_is_refused_and_rewritten(self):
        self.at_the_limit("APPROVE\n\nFine.\n")
        self.assert_next("approve", "approver", f"Rewrite decision-3.md as ESCALATE. {self.LIMIT}")
        before = self.job_bytes()
        res = self.job("advance", JOB, "approved")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(self.LIMIT, res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_a_move_without_the_route_check_is_refused_too(self):
        """`job merge`, `job resolve-check` and others call the shared advance() without asking `job next` first."""
        self.at_the_limit("APPROVE\n\nFine.\n")
        before = self.job_bytes()
        code = ("import sys; sys.path.insert(0, 'factory')\n"
                "from lib.stages.machine import advance, sync\n"
                "from lib.store import load, save\n"
                "save(advance(sync(load(sys.argv[1])), 'approved'))\n")
        res = self.run_cmd([sys.executable, "-c", code, JOB])
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(self.LIMIT, res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual([c for c in self.gh_calls() if c[:2] not in (["pr", "list"], ["pr", "view"])], [])

    def test_changes_come_before_an_escalate_path(self):
        self.at_the_limit("APPROVE\n\nFine.\n")
        self.commit(self.wt, {".claude/x.md": "x\n"})
        self.assert_next("approve", "approver", f"Rewrite decision-3.md as ESCALATE. {self.LIMIT}")

    def test_an_escalate_goes_to_needs_human(self):
        self.at_the_limit("ESCALATE\n\nThe owner decides.\n")
        self.assert_route("needs-human", "none")


class EscalatePathsTest(Env):
    def at_approve(self, decision="APPROVE", **config):
        if config:
            self.set_config(**config)
        self.add_issue(1, "Add dark mode to the app")
        wt = self.make_worktree(JOB, BRANCH)
        self.write_job(stage="approve", branch=BRANCH, round=1)
        (self.job_dir(JOB) / "decision-1.md").write_text(f"{decision}\n\n## Why\nok\n")
        return wt

    def assert_refused(self, name):
        before = self.job_bytes()
        res = self.job("advance", JOB, "approved")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(name, res.stderr)
        self.assertIn("Rewrite decision-1.md as ESCALATE", res.stderr)
        self.assertEqual(self.job_state()["stage"], "approve")
        self.assertEqual(self.job_bytes(), before)

    def test_modified_match_is_refused(self):
        wt = self.at_approve(escalate_paths=[".claude/*"])
        self.commit(wt, {".claude/agents/x.md": "x\n"})
        self.assert_refused(".claude/agents/x.md")

    def test_non_ascii_match_is_refused(self):
        wt = self.at_approve(escalate_paths=[".claude/*"])
        self.commit(wt, {".claude/agents/café.md": "x\n"})
        self.assert_refused(".claude/agents/café.md")

    def test_non_match_is_approved(self):
        wt = self.at_approve(escalate_paths=[".claude/*"])
        self.commit(wt, {"notes.txt": "x\n"})
        res = self.job("advance", JOB, "approved")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_missing_key_changes_nothing(self):
        wt = self.at_approve()
        # the harness copies the real config, which now has the key: drop it
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("escalate_paths", None)
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.commit(wt, {".claude/agents/x.md": "x\n"})
        res = self.job("advance", JOB, "approved")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")

    def test_deleted_match_is_refused(self):
        self.set_config(escalate_paths=["docs/*"])
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"docs/old.md": "x\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        wt = self.at_approve()
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("merge", "-q", "--ff-only", "origin/main", cwd=wt)
        self.commit(wt, {"docs/old.md": None})
        self.assert_refused("docs/old.md")

    def test_added_match_is_refused(self):
        wt = self.at_approve(escalate_paths=["docs/*"])
        self.commit(wt, {"docs/new.md": "x\n"})
        self.assert_refused("docs/new.md")

    def test_rename_out_of_match_is_refused(self):
        self.set_config(escalate_paths=["docs/*"])
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, {"docs/old.md": "some content\nmore\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        wt = self.at_approve()
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("merge", "-q", "--ff-only", "origin/main", cwd=wt)
        self.git("mv", "docs/old.md", "moved.md", cwd=wt)
        self.git("commit", "-q", "-m", "mv", cwd=wt)
        self.assert_refused("docs/old.md")

    def test_needs_human_still_works(self):
        wt = self.at_approve(decision="ESCALATE", escalate_paths=[".claude/*"])
        self.commit(wt, {".claude/agents/x.md": "x\n"})
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")


if __name__ == "__main__":
    unittest.main()
