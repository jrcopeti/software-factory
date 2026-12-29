"""Tests of the `job feedback` command."""

import os
import re
import shutil
import unittest
from datetime import datetime

from tests.stage_env import ADVERSARIAL_PASS, BRANCH, GATE, JOB, OWNERS, PROSE_OWNERS, RouteEnv


class FeedbackRouteTest(RouteEnv):
    """`job feedback` brings a parked job back."""

    def feedback_by(self, arg):
        """A needs-human job whose issue is now titled PRW-23-..., sent back with feedback named by arg."""
        self.add_issue(1, "PRW-23-Add dark mode to the app")
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", arg, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual(self.job_state()["round"], 2)
        self.assertIn("Go on.", (self.d / "feedback-1.md").read_text())

    def test_feedback_takes_the_issue_number(self):
        self.feedback_by("1")

    def test_feedback_takes_an_uppercase_step_name(self):
        self.feedback_by("PRW-23")

    def test_feedback_takes_a_lowercase_step_name(self):
        self.feedback_by("prw-23")

    def test_a_blocked_build_comes_back_only_through_feedback(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nstuck\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["needs-human"])
        self.assert_unblocked_only_by_feedback(1)

    def test_a_review_at_the_limit_comes_back_only_through_feedback(self):
        self.reviewed("VERDICT: CHANGES\n\n## Findings\n1. [build] app.py fix it\n", n=3)
        self.ok("advance", JOB)
        self.write("decision-3.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("advance", JOB)
        self.assertEqual(self.stages(), ["approve", "needs-human"])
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

    def test_a_job_parked_before_events_needs_job_feedback(self):
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.write("feedback-1.md", "# Feedback 1\n\nnewer than decision-1.md\n")
        before = self.job_bytes()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"use `job feedback {JOB}`", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertFalse((self.d / "events.jsonl").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual(self.stages(), ["build"])

    def test_feedback_on_an_escalated_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_feedback_on_an_approved_job_runs_the_approver_again(self):
        self.assert_feedback_runs_the_approver_again("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_approved_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("approved", "APPROVE\n\nFine.\n")

    def test_a_failed_feedback_on_an_escalated_job_keeps_the_decision(self):
        self.assert_a_failed_feedback_keeps_the_decision("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_a_feedback_whose_save_is_refused_renames_nothing(self):
        self.at("approved", pr=5)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.refuse_feedback_on_save()
        self.assertEqual((self.d / "decision-1.md").read_text(), "APPROVE\n\nFine.\n")
        self.assertFalse((self.d / "decision.md").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual((self.d / "decision-1.md").read_text(), "APPROVE\n\nFine.\n")
        self.assertFalse((self.d / "decision.md").exists())

    def test_feedback_on_an_approved_job_without_the_rounds_decision_is_refused(self):
        self.at("approved", pr=5)
        self.write("decision.md", "APPROVE\n\nFine.\n")
        before = self.job_bytes()
        res = self.job("feedback", JOB, stdin="Go on.\n")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("decision-1.md is missing from the job folder", res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(list(self.d.glob("feedback-*.md")), [])

    def test_a_refused_feedback_leaves_the_conflict_path_working(self):
        self.set_config(conflicts={"small_lines": 20, "model": "resolver-model"})
        self.at("approved", pr=5)
        sc = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20}
        self.write_job(**{**self.job_state(), "small_conflict": sc})
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        self.refuse_feedback_on_save()
        state = self.job_state()
        state["small_conflict"]["checked"] = self.head()  # what resolve-check records before it advances
        self.write_job(**state)
        self.ok("advance", JOB, "gate")
        self.assertEqual(self.job_state()["stage"], "gate")


class FeedbackBehindTheBaseTest(RouteEnv):
    """`job feedback` takes a job with a pushed PR branch only when the branch has the base."""

    def parked(self, **fields):
        """A needs-human job whose base moved on, with origin/main stale in the checkout."""
        self.at("needs-human", owners=PROSE_OWNERS, **fields)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        old = self.git("rev-parse", "origin/main")
        self.base_commit({"other.py": "y = 1\n"})
        self.git("update-ref", "refs/remotes/origin/main", old)

    def test_feedback_behind_the_base_waits_for_sync_base(self):
        self.parked(pr=5)
        before = self.job_bytes()
        for text in ("Go on.\n", "1. [prose] README.md: reword it\n"):
            with self.subTest(text):
                res = self.job("feedback", JOB, stdin=text)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("run `job sync-base 1` first", res.stderr)
                self.assertEqual(list(self.d.glob("feedback-*.md")), [])
                self.assertEqual(self.job_bytes(), before)
                self.assertEqual(self.events(), [])
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")
        self.assertEqual(self.job_state()["round_head"], self.head())

    def test_feedback_waits_when_only_the_worktree_has_the_base(self):
        self.parked(pr=5)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        res = self.job("feedback", JOB, stdin="Go on.\n")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("run `job sync-base 1` first", res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human")

    def test_a_blocked_builders_leftover_work_is_named_and_pushing_it_unblocks_feedback(self):
        self.parked(pr=5)
        (self.wt / "app.py").write_text("x = 2\n")
        self.assertIn("commit and push them, or discard them, then sync again", self.job("sync-base", JOB).stderr)
        self.commit(self.wt, {"app.py": "x = 2\n"})
        self.assertIn("push or drop the local commits, then sync again", self.job("sync-base", JOB).stderr)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")

    def merge_on_github(self):
        """Main moves on and is merged into the PR branch on origin, not in the worktree. Returns the merge."""
        self.base_commit({"app.py": "x = 'main'\n", "other.py": "y = 1\n"})
        old = self.head()
        self.git("merge", "-q", "-X", "ours", "--no-edit", "origin/main", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        merge = self.head()
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        return merge

    def run_printed(self, res):
        """Run the command a refusal prints exactly as printed, in a shell, as the owner would."""
        command = re.search(r"`(git -C [^`]+)`", res.stderr)
        self.assertTrue(command, res.stderr)
        return self.run_cmd(["sh", "-c", command[1]], cwd=self.tmp)

    def test_a_merge_made_on_github_is_taken_in_before_feedback(self):
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        merge = self.merge_on_github()
        before = self.job_bytes()
        command = ["merge", "--ff-only", f"origin/{BRANCH}"]
        for args in (("sync-base", JOB), ("feedback", JOB)):
            with self.subTest(args[0]):
                res = self.job(*args, stdin="Rename x.\n")
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(f"`git -C {self.wt} {' '.join(command)}`", res.stderr)
                self.assertEqual(self.job_bytes(), before)
                self.assertEqual(list(self.d.glob("feedback-*.md")), [])
        self.assertEqual(self.run_printed(res).returncode, 0)
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="Rename x.\n")
        self.assertEqual(self.job_state()["round_head"], merge)
        self.ready_build(2)
        self.assert_next("gate", GATE, "none")

    def diverged(self, files):
        """A needs-human job with a merge made on GitHub and an unpushed commit of files in the worktree. Both
        commands refuse it and change nothing. Returns the last refusal and the two commits."""
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        merge = self.merge_on_github()
        self.commit(self.wt, files)
        mine, before = self.head(), self.job_bytes()
        for args in (("sync-base", JOB), ("feedback", JOB)):
            with self.subTest(args[0]):
                res = self.job(*args, stdin="Go on.\n")
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("the worktree has commits that aren't on origin", res.stderr)
                self.assertNotIn("--ff-only", res.stderr)
                self.assertEqual((self.job_bytes(), self.head()), (before, mine))
                self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), merge)
        return res, merge, mine

    def assert_both_kept(self, merge, mine):
        """sync-base and feedback take the job, and origin's branch holds both commits."""
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="Go on.\n")
        tip = self.git("rev-parse", BRANCH, cwd=self.origin)
        self.assertEqual(self.job_state()["round_head"], tip)
        for commit in (merge, mine):
            self.git("merge-base", "--is-ancestor", commit, tip, cwd=self.origin)

    def test_the_command_printed_for_a_diverged_worktree_keeps_both_sides(self):
        res, merge, mine = self.diverged({"mine.py": "z = 1\n"})
        out = self.run_printed(res)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assert_both_kept(merge, mine)
        self.assertEqual([(self.wt / f).read_text() for f in ("other.py", "mine.py")], ["y = 1\n", "z = 1\n"])

    def test_a_diverged_worktree_that_conflicts_is_resolved_and_pushed(self):
        res, merge, mine = self.diverged({"other.py": "y = 'mine'\n"})
        self.assertNotEqual(self.run_printed(res).returncode, 0)
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), merge)
        self.commit(self.wt, {"other.py": "y = 'both'\n"})
        push = re.search(r"&& (git -C [^`]+ push [^`]+)`", res.stderr)[1]
        self.assertEqual(self.run_cmd(["sh", "-c", push], cwd=self.tmp).returncode, 0)
        self.assert_both_kept(merge, mine)

    def test_a_merge_made_on_github_during_build_is_taken_in_after_a_blocked_build(self):
        self.at("build", pr=5, round=2)
        self.write_job(**{**self.job_state(), "round_head": self.head()})
        merge = self.merge_on_github()
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\norigin has commits the worktree lacks\n")
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual(self.run_printed(self.job("sync-base", JOB)).returncode, 0)
        self.ok("sync-base", JOB)
        self.ok("feedback", JOB, stdin="They are in, go on.\n")
        self.assertEqual((self.job_state()["round"], self.job_state()["round_head"]), (3, merge))
        self.ready_build(3)
        self.assert_next("gate", GATE, "none")

    def move_worktree(self):
        """Move the job's worktree under a folder with a space in its name."""
        path = self.tmp / "work trees" / JOB
        path.parent.mkdir()
        self.git("worktree", "move", self.wt, path)
        self.wt = path
        self.write_job(**{**self.job_state(), "worktree": str(path)})

    def test_the_command_for_origins_commits_works_in_a_path_with_a_space(self):
        self.at("needs-human", pr=5)
        merge = self.merge_on_github()
        self.move_worktree()
        out = self.run_printed(self.job("sync-base", JOB))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.head(), merge)

    def test_the_hand_merge_works_in_a_path_with_a_space(self):
        self.at("needs-human")
        self.base_commit({"other.py": "y = 1\n"})
        self.move_worktree()
        out = self.run_printed(self.job("sync-base", JOB))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual((self.wt / "other.py").read_text(), "y = 1\n")

    def test_the_hand_merge_takes_in_a_merge_made_on_github(self):
        self.at("build")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nI need other.py from main\n")
        self.ok("advance", JOB)
        merge = self.merge_on_github()
        self.git("update-ref", f"refs/remotes/origin/{BRANCH}", self.head())  # nothing has fetched the merge yet
        self.assertEqual(self.run_printed(self.job("sync-base", JOB)).returncode, 0)
        self.assertEqual(self.head(), merge)
        self.ok("feedback", JOB, stdin="It is there now.\n")
        self.ready_build(2)  # its push is a fast-forward of origin's branch
        self.assert_next("gate", GATE, "none")

    def test_feedback_before_the_hand_merge_still_has_a_way_out(self):
        self.at("build")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nI need other.py from main\n")
        self.ok("advance", JOB)
        merge = self.merge_on_github()
        self.ok("feedback", JOB, stdin="It is there now.\n")
        self.commit(self.wt, {"mine.py": "z = 1\n"})  # round 2's push is rejected, so it blocks
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\norigin has commits the worktree lacks\n")
        self.ok("advance", JOB)
        self.assertEqual(self.run_printed(self.job("sync-base", JOB)).returncode, 0)
        self.git("merge-base", "--is-ancestor", merge, "HEAD", cwd=self.wt)
        self.assertTrue((self.wt / "mine.py").exists())
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.ready_build(3)
        self.assert_next("gate", GATE, "none")

    def test_the_printed_hand_merge_brings_the_base_in(self):
        self.at("build")
        old = self.git("rev-parse", "origin/main")
        self.base_commit({"other.py": "y = 1\n"})
        self.git("update-ref", "refs/remotes/origin/main", old)  # nothing has fetched the new main yet
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nI need other.py from main\n")
        self.ok("advance", JOB)
        self.assertEqual(self.run_printed(self.job("sync-base", JOB)).returncode, 0)
        self.ok("feedback", JOB, stdin="It is there now.\n")
        self.assertEqual((self.job_state()["stage"], self.job_state()["round_head"]), ("build", self.head()))
        self.assertTrue((self.wt / "other.py").exists())
        self.ready_build(2)
        self.assert_next("gate", GATE, "none")

    def test_feedback_on_a_job_with_no_pr_skips_the_base_check(self):
        self.parked()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")

    def test_feedback_on_a_job_with_no_branch_on_origin_skips_the_base_check(self):
        self.parked(pr=5)
        self.git("push", "-q", "origin", "--delete", BRANCH, cwd=self.wt)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["stage"], "build")


class ReviewersAfterASyncTest(RouteEnv):
    """The reviewers of the round that [prose] feedback starts after a sync-base."""

    EVERY = "reviewer-spec, reviewer-code, reviewer-adversarial"

    def reviewed_round(self, stage, late=None):
        """Round 1 passed its gate and every review, then late was pushed, and the job waits in stage."""
        self.at(stage, pr=5, owners=PROSE_OWNERS,
                agents={"reviewers": {"spec": "sonnet", "code": "sonnet", "adversarial": "sonnet"}},
                prose={"head": "0" * 40, "files": ["README.md"], "mode": "brief", "round": 1, "briefed": 0})
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.checks("PASS")
        for r, text in {"spec": "VERDICT: PASS\n", "code": "VERDICT: PASS\n", "adversarial": ADVERSARIAL_PASS}.items():
            self.write(f"round-1/review-{r}.md", text)
        if late:
            self.push(late)

    def base_moves_and_syncs(self, name):
        self.base_commit({name: "y = 1\n"})
        self.ok("sync-base", JOB)
        self.assertTrue((self.wt / name).exists())

    def assert_picks_after_prose_round(self, run, n):
        """[prose] feedback, a prose-only round n and a passed gate, then next names run."""
        self.ok("feedback", JOB, stdin="1. [prose] README.md: reword it\n")
        self.assertEqual(self.job_state()["stage"], "prose")
        self.push({"README.md": f"reworded {n}\n"})
        self.write("prose.md", f"STATUS: READY\n\n## Log\n### Round {n}\nreworded\n")
        self.ok("advance", JOB)
        self.checks("PASS", n)
        self.assert_next("review", run, f"<header> Review round {n}.")

    def test_code_pushed_after_the_gate_is_still_reviewed_after_a_sync(self):
        self.reviewed_round("needs-human", late={"app.py": "x = 'never reviewed'\n"})
        self.base_moves_and_syncs("other.py")
        self.assert_picks_after_prose_round(self.EVERY, 2)

    def test_a_second_sync_does_not_hide_the_code_pushed_after_the_gate(self):
        self.reviewed_round("approved", late={"app.py": "x = 'never reviewed'\n"})
        self.base_moves_and_syncs("other.py")
        self.base_moves_and_syncs("another.py")
        self.assert_picks_after_prose_round(self.EVERY, 2)

    def test_a_sync_of_a_fully_reviewed_head_keeps_the_smaller_pick(self):
        self.reviewed_round("needs-human")
        self.base_moves_and_syncs("other.py")
        self.assert_picks_after_prose_round("reviewer-spec", 2)

    def test_the_round_after_that_goes_back_to_the_smaller_pick(self):
        self.reviewed_round("needs-human", late={"app.py": "x = 'never reviewed'\n"})
        self.base_moves_and_syncs("other.py")
        self.assert_picks_after_prose_round(self.EVERY, 2)
        for r, text in {"spec": "VERDICT: PASS\n", "code": "VERDICT: PASS\n", "adversarial": ADVERSARIAL_PASS}.items():
            self.write(f"round-2/review-{r}.md", text)
        self.ok("advance", JOB)
        self.write("decision-2.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("advance", JOB)
        self.assert_picks_after_prose_round("reviewer-spec", 3)

    def interrupted_sync(self, script):
        """Code is pushed after round 1's gate, main moves, and the first sync-base stops under this git wrapper
        once origin holds its merge. The owner then does only what each refusal prints, up to the feedback."""
        self.reviewed_round("needs-human", late={"app.py": "x = 'never reviewed'\n"})
        self.base_commit({"other.py": "y = 1\n"})
        res = self.job("feedback", JOB, stdin="1. [prose] README.md: reword it\n")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("job sync-base", res.stderr)
        before = self.head()
        fake = self.tmp / "fakebin" / "git"
        fake.write_text(script.format(git=shutil.which("git"), down=self.tmp / "down"))
        fake.chmod(0o755)
        self.assertNotEqual(self.job("sync-base", JOB).returncode, 0)
        fake.unlink()  # the network, or the session, is back
        self.git("fetch", "origin", BRANCH, cwd=self.wt)
        self.assertNotEqual(self.git("rev-parse", f"origin/{BRANCH}", cwd=self.wt).strip(), before)
        res = self.job("sync-base", JOB)
        if res.returncode:
            command = re.search(r"`(git -C [^`]+)`", res.stderr)[1]
            self.assertEqual(self.run_cmd(["sh", "-c", command], cwd=self.tmp).returncode, 0)
            self.ok("sync-base", JOB)

    def test_connection_lost_after_the_push_landed(self):
        """origin takes the sync's push, then the network drops: the push and the ls-remote after it both fail."""
        self.interrupted_sync(
            '#!/bin/sh\n'
            'if [ -e "{down}" ] && [ "$1" = ls-remote ]; then echo "could not resolve host" >&2; exit 128; fi\n'
            '"{git}" "$@" || exit $?\n'
            'if [ "$1" = push ]; then touch "{down}"; echo "the remote end hung up" >&2; exit 128; fi\n')
        self.assert_picks_after_prose_round(self.EVERY, 2)

    def test_killed_after_the_push(self):
        """job dies once the push landed, before it does anything else."""
        self.interrupted_sync('#!/bin/sh\n"{git}" "$@" || exit $?\nif [ "$1" = push ]; then kill -9 $PPID; fi\n')
        self.assert_picks_after_prose_round(self.EVERY, 2)

    def test_killed_as_the_merges_gate_ends(self):
        """job dies with checks.md naming the merge and nothing pushed. The owner pushes the merge, as the next
        refusal offers, and syncs again."""
        self.reviewed_round("needs-human", late={"app.py": "x = 'never reviewed'\n"})
        self.base_commit({"other.py": "y = 1\n"})
        before = self.head()
        gate = self.repo / "factory" / "bin" / "gate"
        real = gate.read_text()
        gate.with_name("real-gate").write_text(real)
        gate.write_text("import os, signal, subprocess, sys\n"
                        "from pathlib import Path\n"
                        "subprocess.run([sys.executable, Path(__file__).with_name('real-gate'), *sys.argv[1:]])\n"
                        "os.kill(os.getppid(), signal.SIGKILL)\n")
        self.assertNotEqual(self.job("sync-base", JOB).returncode, 0)
        gate.write_text(real)
        self.assertNotEqual(self.head(), before)
        self.assertIn(f"COMMIT: {self.head()}", (self.d / "round-1" / "checks.md").read_text())
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), before)
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("push or drop the local commits, then sync again", res.stderr)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.ok("sync-base", JOB)
        self.assert_picks_after_prose_round(self.EVERY, 2)

    def test_code_pushed_after_the_gate_in_two_rounds_is_reviewed_both_times(self):
        self.reviewed_round("needs-human", late={"app.py": "x = 'never reviewed'\n"})
        self.base_moves_and_syncs("other.py")
        self.assert_picks_after_prose_round(self.EVERY, 2)
        for r, text in {"spec": "VERDICT: PASS\n", "code": "VERDICT: PASS\n", "adversarial": ADVERSARIAL_PASS}.items():
            self.write(f"round-2/review-{r}.md", text)
        self.ok("advance", JOB)
        self.write("decision-2.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("advance", JOB)
        self.push({"app.py": "x = 'not reviewed either'\n"})
        self.base_moves_and_syncs("another.py")
        self.assert_picks_after_prose_round(self.EVERY, 3)


GATE_FAILED = (" The gate failed on the commit this round began at: read round-1/checks.md and checks.log, "
               "and fix what is yours to fix.")
PROSE_ITEMS = ("1. [prose] README.md: say dark mode is on\n   by default.\n"
               "2. [prose] Name the toggle in `README.md`.\n")


class FeedbackAfterAFailingSyncTest(RouteEnv):
    """The round that feedback starts after `sync-base` pushed a merge that fails the gate."""

    BUILDER = ("<header> Build round 2. The user gave feedback: read feedback-1.md and address it, push, and update "
               "build.md for round 2.")

    def synced(self, build="STATUS: READY\n\n# Build\n", checks=1):
        """A needs-human job with this build.md, whose sync-base pushed a merge that checks.sh exits checks on."""
        self.at("needs-human", pr=5, owners=PROSE_OWNERS)
        self.write("build.md", build)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.base_commit({"other.py": "y = 1\n"})
        self.set_checks(checks)
        self.ok("sync-base", JOB)
        self.assertIn(f"GATE: {'FAIL' if checks else 'PASS'}\nCOMMIT: {self.head()}\n",
                      (self.d / "round-1" / "checks.md").read_text())
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), self.head())

    def test_the_builder_is_told_about_the_failed_gate(self):
        self.synced()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["round_head"], self.head())
        self.assert_next("build", "builder", self.BUILDER + GATE_FAILED)

    def test_prose_feedback_goes_to_the_prose_writer_who_is_told_too(self):
        self.synced()
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        self.assertEqual(self.job_state()["stage"], "prose")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2." + GATE_FAILED)

    def test_after_a_blocked_build_both_agents_are_told_until_each_has_run(self):
        self.synced(build="STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        self.assertEqual(self.job_state()["stage"], "build")
        self.assert_next("build", "builder", self.BUILDER + GATE_FAILED)
        self.ready_build(2)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2." + GATE_FAILED)
        self.assertEqual(self.job_state()["stage"], "prose")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2." + GATE_FAILED)
        self.push({"README.md": "reworded\n"})
        self.write("prose.md", "STATUS: READY\n")
        self.assertNotIn(GATE_FAILED, self.job("next", JOB).stdout)  # a refusal prompt
        self.write("prose.md", "STATUS: READY\n\n## Log\n### Round 2\nreworded\n")
        self.ok("advance", JOB)
        self.checks("FAIL", 2)
        self.ok("advance", JOB)
        fix = self.job("next", JOB).stdout
        self.assertIn("Build round 2, fix pass 1.", fix)
        self.assertNotIn(GATE_FAILED, fix)
        self.ok("brief-add", JOB, "README.md", "dark mode follows the system setting")
        self.ready_build(3)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")  # it has run this round

    def test_a_prose_writer_blocked_after_the_failed_gate_is_told_in_the_next_round(self):
        self.synced()
        self.write("prose.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")  # newer than round 1's checks.md
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2." + GATE_FAILED)

    def test_a_merge_whose_gate_passed_adds_nothing(self):
        self.synced(build="STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n", checks=0)
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        self.assert_next("build", "builder", self.BUILDER)
        self.ready_build(2)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_a_failed_gate_on_an_earlier_commit_adds_nothing(self):
        self.synced()
        self.push({"app.py": "x = 2\n"})
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_next("build", "builder", self.BUILDER)


class FeedbackByTagTest(RouteEnv):
    """`job feedback` routes tagged feedback: all-[prose] to the prose-writer, else to the builder."""

    def parked(self, stage, decision, **fields):
        """A job in stage at round 1 with a PR, a READY build and this decision-1.md."""
        self.at(stage, pr=5, owners=PROSE_OWNERS, **fields)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.write("decision-1.md", decision)

    def assert_prose_round(self, old, decision):
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"]), ("prose", 2))
        self.assertEqual(state["brief_add"], [
            {"round": 2, "path": "README.md", "fact": "README.md: say dark mode is on by default."},
            {"round": 2, "path": "README.md", "fact": "Name the toggle in `README.md`."}])
        self.assertEqual((self.d / "brief-add.md").read_text(),
                         "# Brief additions\n\n### README.md\n- round 2: README.md: say dark mode is on by default.\n"
                         "- round 2: Name the toggle in `README.md`.\n")
        self.assertEqual(state["prose"]["briefed"], 2)
        self.assertEqual([self.events()[-1][k] for k in ("kind", "from", "to", "round")], ["advance", old, "prose", 2])
        self.assertEqual((self.d / "decision-1.md").read_text(), decision)
        self.assertFalse((self.d / "decision.md").exists())
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def test_all_prose_feedback_on_an_escalated_job_goes_to_the_prose_writer(self):
        self.parked("needs-human", "ESCALATE\n\nThe owner decides.\n")
        self.assert_prose_round("needs-human", "ESCALATE\n\nThe owner decides.\n")

    def test_all_prose_feedback_on_an_approved_job_goes_to_the_prose_writer(self):
        self.parked("approved", "APPROVE\n\nFine.\n")
        self.assert_prose_round("approved", "APPROVE\n\nFine.\n")

    def test_mixed_feedback_goes_to_the_builder_and_then_the_prose_writer(self):
        self.parked("needs-human", "ESCALATE\n\nThe owner decides.\n",
                    prose={"head": "0" * 40, "files": ["README.md"], "mode": "brief", "round": 1, "briefed": 0})
        self.ok("feedback", JOB, stdin="1. [build] Make app.py faster.\n2. [prose] README.md: note\nthe speed.\n")
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"]), ("build", 2))
        self.assertEqual(state["brief_add"], [{"round": 2, "path": "README.md", "fact": "README.md: note the speed."}])
        self.ready_build(2)
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")
        self.assertIn("- round 2: README.md: note the speed.", (self.d / "brief-add.md").read_text())

    def test_untagged_feedback_goes_to_the_builder_and_adds_no_brief(self):
        self.parked("needs-human", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="1. Make app.py faster.\n2. Reword README.md.\n")
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"]), ("build", 2))
        self.assertNotIn("brief_add", state)

    def test_all_prose_feedback_after_a_blocked_build_goes_to_the_builder(self):
        self.at("build", owners=PROSE_OWNERS)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"], state["pr"]), ("build", 2, None))
        self.assertEqual([e["path"] for e in state["brief_add"]], ["README.md", "README.md"])
        self.assertEqual(self.stages(), ["needs-human", "build"])

    def test_prose_feedback_with_an_accepted_resolver_merge_is_refused(self):
        self.parked("approved", "APPROVE\n\nFine.\n")
        sc = {"base": "a" * 40, "head": self.head(), "files": ["app.py"], "lines": 2, "small_lines": 20,
              "checked": self.head()}
        self.write_job(**{**self.job_state(), "small_conflict": sc})
        before = self.job_bytes()
        res = self.job("feedback", JOB, stdin=PROSE_ITEMS)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"run `job advance {JOB}` first", res.stderr)
        self.assertEqual(list(self.d.glob("feedback-*.md")), [])
        self.assertEqual(self.job_bytes(), before)
        self.assertFalse((self.d / "events.jsonl").exists())

    def test_bad_tagged_feedback_is_refused_and_writes_nothing(self):
        cases = {
            "a [docs] item": (PROSE_OWNERS, "1. [docs] README.md fix it\n", "feedback item 1 has tag [docs]"),
            "an untagged item beside a tagged one": (PROSE_OWNERS, "1. [prose] README.md fix it\n2. app.py too\n",
                                                     "feedback item 2 has tag none"),
            "a [prose] item naming no prose file": (
                PROSE_OWNERS, "1. [build] app.py\n2. [prose] reword templates/README.md\n",
                "[prose] feedback item 2 names no file in owners.prose (README.md)"),
            "a [prose] item on a job with no prose files": (
                OWNERS, "1. [prose] README.md fix it\n", f"feedback item 1 is [prose], but {JOB} has no prose files"),
        }
        self.parked("needs-human", "ESCALATE\n\nThe owner decides.\n")
        for case, (owners, text, error) in cases.items():
            with self.subTest(case):
                self.write_job(**{**self.job_state(), "owners": owners})
                before, events = self.job_bytes(), self.events()
                res = self.job("feedback", JOB, stdin=text)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(error, res.stderr)
                self.assertEqual(list(self.d.glob("feedback-*.md")), [])
                self.assertEqual(self.job_bytes(), before)
                self.assertEqual(self.events(), events)


if __name__ == "__main__":
    unittest.main()
