"""Tests of the `job advance` command."""

import json
import os
import re
import shutil
import unittest

from tests.harness import Env
from tests.stage_env import (ADVERSARIAL_PASS, BRANCH, JOB, OWNERS, ROUTED, WHERE_I_RAN, BehindTheBaseEnv, NextEnv,
                             RouteEnv)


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
        self.review("adversarial", adversarial + WHERE_I_RAN)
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
        self.review("adversarial", ADVERSARIAL_PASS)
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


class AdvanceRouteTest(RouteEnv):
    """`job advance` logs each move and refuses a bad one."""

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
        self.assertFalse((self.d / "job.tmp").exists())

    def test_a_move_whose_temp_file_cannot_be_written_logs_nothing(self):
        self.at("build")
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        (self.d / "job.tmp").mkdir()
        events = self.d / "events.jsonl"
        events_before = events.read_bytes() if events.exists() else None
        before = self.job_bytes()
        res = self.job("advance", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(events.read_bytes() if events.exists() else None, events_before)
        self.assertEqual(self.job_bytes(), before)
        self.assertTrue((self.d / "job.tmp").is_dir())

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


class ConflictRoundWalkTest(BehindTheBaseEnv):
    """A conflict round from its start to the next approval."""

    def test_a_conflict_round_goes_through_the_gate_and_the_reviewers_to_approval(self):
        self.parked("approved", base={"app.py": "x = 'main'\n"}, pr=5)
        self.write_job(**{**self.job_state(), "owners": OWNERS})
        self.ok("advance", JOB, "build")
        self.ready_build(2)
        self.ok("advance", JOB)
        self.checks("PASS", 2)
        self.ok("advance", JOB)
        self.write("round-2/review-code.md", "VERDICT: PASS\n")
        self.write("round-2/review-adversarial.md", ADVERSARIAL_PASS)
        self.ok("advance", JOB)
        self.write("decision-2.md", "APPROVE\n\nFine.\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["build", "gate", "review", "approve", "approved"])
        headings = [re.search(r"### Factory: .*", c[-1])[0] for c in self.gh_calls() if c[:2] == ["pr", "comment"]]
        self.assertEqual(headings, ["### Factory: conflict round", "### Factory: approved, the owner merges"])


class TransitionTest(Env):
    def test_legal_intake_to_spec(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake()
        self.assertEqual(self.route(JOB).returncode, 0)
        res = self.job("advance", JOB, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        job = self.job_state()
        self.assertEqual(job["stage"], "spec")
        self.assertEqual(job["branch"], BRANCH)
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=job["worktree"]), BRANCH)
        self.assert_no_merge_call()

    def test_legal_intake_to_needs_info(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job()
        self.write_intake(decision="NEEDS-INFO")
        res = self.job("advance", JOB, "needs-info")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-info")
        self.assert_no_merge_call()

    def test_illegal_transition_leaves_job_json_unchanged(self):
        cases = [("intake", "build"), ("spec", "review"), ("rejected", "build"),
                 ("rejected", "merged"), ("merged", "build"), ("merged", "rejected")]
        for old, new in cases:
            with self.subTest(old=old, new=new):
                self.write_job(stage=old, pr=5, agents=ROUTED)
                self.write_intake()
                self.set_pr(5, "MERGED")
                before = self.job_bytes()
                res = self.job("advance", JOB, new)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("not a legal transition", res.stderr)
                self.assertEqual(self.job_bytes(), before)

    def test_reject_intake_refuses_spec(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(agents=ROUTED)
        self.write_intake(decision="REJECT")
        before = self.job_bytes()
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("next picks rejected, not spec", res.stderr)
        self.assertEqual(self.job_bytes(), before)


class ScratchCleanupTest(Env):
    """A job that ends removes its builder's and reviewers' scratch worktrees, and nothing beside them."""

    def scratch(self, lens):
        path = self.repo / ".worktrees" / f"{JOB}-{lens}"
        self.git("worktree", "add", "-q", "--detach", path, "origin/main")
        return path

    def end(self, stage):
        self.add_issue(1, "Add dark mode to the app")
        if stage == "merged":
            self.write_job(stage="approved", pr=5, branch=BRANCH)
            self.set_pr(5, "MERGED")
        else:
            self.write_job(stage="needs-human", pr=5, branch=BRANCH)
            (self.job_dir(JOB) / "rejection.md").write_text("# Rejected\n\nNot wanted.\n")
        res = self.job("advance", JOB, stage)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], stage)

    def assert_gone(self, *paths):
        listed = self.git("worktree", "list", "--porcelain")
        for path in paths:
            self.assertFalse(path.exists() or path.is_symlink(), path)
            self.assertNotIn(path.name, listed)

    def test_merged_removes_both_scratch_worktrees(self):
        self.make_worktree(JOB, BRANCH)
        paths = self.scratch("mutant"), self.scratch("adversarial")
        self.end("merged")
        self.assert_gone(*paths)

    def test_rejected_removes_both_scratch_worktrees(self):
        self.make_worktree(JOB, BRANCH)
        paths = self.scratch("mutant"), self.scratch("adversarial")
        self.end("rejected")
        self.assert_gone(*paths)

    def test_an_ended_job_removes_the_builders_flips_worktree(self):
        for stage in ("merged", "rejected"):
            with self.subTest(stage):
                path = self.scratch("flips")
                self.end(stage)
                self.assert_gone(path)

    def test_scratch_worktrees_go_when_the_main_worktree_is_gone(self):
        for stage in ("merged", "rejected"):
            with self.subTest(stage):
                paths = self.scratch("mutant"), self.scratch("adversarial")
                self.assertFalse((self.repo / ".worktrees" / JOB).exists())
                self.end(stage)
                self.assert_gone(*paths)

    def test_untracked_scratch_folder_is_deleted(self):
        path = self.repo / ".worktrees" / f"{JOB}-mutant"
        (path / "sub").mkdir(parents=True)
        (path / "sub" / "left.txt").write_text("left over\n")
        self.end("merged")
        self.assert_gone(path)

    def test_sibling_worktree_survives(self):
        hand = self.repo / ".worktrees" / f"{JOB}-manual"
        hand.mkdir(parents=True)
        (hand / "notes.txt").write_text("mine\n")
        tracked = self.repo / ".worktrees" / f"{JOB}-manual-git"
        self.git("worktree", "add", "-q", "--detach", tracked, "origin/main")
        (tracked / "work.txt").write_text("mine too\n")
        self.scratch("mutant")
        self.end("merged")
        self.assertEqual((hand / "notes.txt").read_text(), "mine\n")
        self.assertEqual((tracked / "work.txt").read_text(), "mine too\n")
        self.assertIn(str(tracked.resolve()), self.git("worktree", "list", "--porcelain"))

    def test_symlink_is_unlinked_and_its_target_kept(self):
        target = self.repo / ".worktrees" / f"{JOB}-manual-git"
        self.git("worktree", "add", "-q", "--detach", target, "origin/main")
        (target / "work.txt").write_text("mine\n")
        link = self.repo / ".worktrees" / f"{JOB}-mutant"
        link.symlink_to(target)
        self.end("merged")
        self.assertFalse(link.is_symlink())
        self.assertEqual((target / "work.txt").read_text(), "mine\n")
        self.assertIn(str(target.resolve()), self.git("worktree", "list", "--porcelain"))

    def test_dangling_symlink_is_unlinked(self):
        link = self.repo / ".worktrees" / f"{JOB}-mutant"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(self.repo / ".worktrees" / f"{JOB}-gone")
        self.end("merged")
        self.assertFalse(os.path.lexists(link))

    def test_locked_scratch_worktree_is_removed(self):
        # A crash during `git worktree add` leaves the worktree locked "initializing".
        paths = self.scratch("mutant"), self.scratch("adversarial")
        self.git("worktree", "lock", "--reason", "initializing", paths[0])
        self.end("merged")
        self.assert_gone(*paths)

    def test_stale_scratch_entry_is_pruned(self):
        path = self.scratch("mutant")
        shutil.rmtree(path)
        self.assertIn(path.name, self.git("worktree", "list", "--porcelain"))
        self.end("merged")
        self.assert_gone(path)

    def test_a_failed_delete_does_not_block_the_move(self):
        locked = self.repo / ".worktrees" / f"{JOB}-mutant" / "locked"
        locked.mkdir(parents=True)
        (locked / "stuck.txt").write_text("stuck\n")
        locked.chmod(0o500)
        self.addCleanup(locked.chmod, 0o700)
        self.end("merged")
        self.assertTrue((locked / "stuck.txt").exists())
        events = (self.job_dir(JOB) / "events.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(events[-1])["to"], "merged")

    def test_a_non_terminal_move_keeps_the_scratch_worktrees(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "CLOSED")
        paths = self.scratch("mutant"), self.scratch("adversarial")
        res = self.job("advance", JOB, "needs-human")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        listed = self.git("worktree", "list", "--porcelain")
        for path in paths:
            self.assertTrue(path.is_dir(), path)
            self.assertIn(path.name, listed)


if __name__ == "__main__":
    unittest.main()
