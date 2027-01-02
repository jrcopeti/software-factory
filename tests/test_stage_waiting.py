"""Tests of the waiting stage of `job next` and `job advance`."""

import json
import os
import re
import unittest
from pathlib import Path

from tests.harness import Env
from tests.stage_env import BRANCH, JOB, BehindTheBaseEnv, NextEnv, RouteEnv


class WaitingNextTest(NextEnv):
    """`job next` at the waiting stage."""

    def test_needs_info(self):
        self.write_job(stage="needs-info")
        self.assert_next("needs-info", "none", "none")

    def test_approved_with_a_small_conflict(self):
        self.at("approved", pr=5, small_conflict={"base": "a", "head": "b", "files": ["app.py"],
                                                  "lines": 2, "small_lines": 20})
        self.assert_next("approved", f"factory/bin/job resolve-check {JOB}", "none")

    def test_approved_without_a_small_conflict(self):
        self.at("approved", pr=5)
        self.assert_next("approved", "none", "none")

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


class WaitingRouteTest(RouteEnv):
    """`job advance` from the waiting stage."""

    def test_approved_refuses_the_gate_and_prose(self):
        self.at("approved", pr=5)
        self.assert_refused("approved", "none", {"gate", "prose"})

    def test_needs_human_to_prose_only_through_job_feedback(self):
        self.at("build", pr=5, owners={"prose": ["README.md"], "build": ["app.py"]})
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.write("feedback-1.md", "# Feedback 1\n\n1. [prose] README.md: say it.\n")
        before, events = self.job_bytes(), self.events()
        res = self.job("advance", JOB, "prose")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(f"job feedback {JOB}", res.stderr)
        self.assertEqual(self.job_bytes(), before)
        self.assertEqual(self.events(), events)


class ConflictRoundTest(BehindTheBaseEnv):
    """`job advance <id> build` on an approved job with no newer feedback: a round when its branch conflicts."""

    CONFLICT = {"app.py": "x = 'main'\n"}

    def comments(self):
        return [c[c.index("--body") + 1].split("\n", 1)[1] for c in self.gh_calls() if c[:3] == ["pr", "comment", "5"]]

    def labels(self):
        return [c[3:] for c in self.gh_calls() if c[:2] == ["issue", "edit"]]

    def unmarkable(self, **fields):
        """An approved job whose branch changed a file that the base deleted."""
        self.seeded({"old.py": "a = 1\n"})
        self.parked("approved", pr=5, **fields)
        self.push({"old.py": "a = 2\n"})
        self.base_commit({"old.py": None})

    def max_rounds(self):
        return json.loads((self.repo / "factory" / "config.json").read_text())["max_rounds"]

    def state(self):
        files = {p.name: p.read_bytes() for p in self.d.rglob("*") if p.is_file() and p.name != ".lock"}
        folders = sorted(p.name for p in self.d.glob("round-*"))
        return self.head(), self.on_origin(), files, folders, self.labels(), self.comments()

    def assert_refused_unchanged(self, *says):
        before = self.state()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        for text in says:
            self.assertIn(text, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.state(), before)
        return res

    def assert_conflict_round(self, old, pushed):
        """Round 2 began on a merge of origin's main into old that origin lacks, with one comment."""
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"], state["round_head"]), ("build", 2, self.head()))
        self.assertEqual(state["round_limit"], 1 + self.max_rounds())
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=self.wt).split()[1:],
                         [old, self.on_origin("main")])
        self.assertIn("<<<<<<< HEAD\n", (self.wt / "app.py").read_text())
        self.assertEqual(self.on_origin(), pushed)
        self.assert_no_merge_left()
        self.assertEqual(list(self.d.glob("feedback-*.md")), [])

    COMMENT = ("### Factory: conflict round\n\nThe branch conflicts with the base, `main`. The builder will resolve the "
               "conflict in round 2.")

    def test_a_conflict_starts_a_round_without_feedback(self):
        self.parked("approved", base=self.CONFLICT, pr=5)
        old, keys = self.head(), set(self.job_state())
        self.assert_next("approved", "none", "none")
        self.ok("advance", JOB, "build")
        self.assert_conflict_round(old, old)
        self.assertEqual(set(self.job_state()) - keys, {"last_picked", "tokens"})  # what every new round saves
        self.assertEqual(self.labels(), [["--remove-label", "factory:approved"]])
        self.assertEqual(self.comments(), [self.COMMENT])
        self.assertEqual(self.stages(), ["build"])
        self.assert_next("build", "builder", "<header> Build round 2." + self.conflict())

    def test_older_feedback_does_not_count(self):
        self.parked("approved", base=self.CONFLICT, pr=5)
        self.write("feedback-1.md", "# Feedback 1\n\nold\n")
        os.utime(self.d / "feedback-1.md", (0, 0))
        self.review("code", "VERDICT: PASS\n")  # round 1's reports are newer than the feedback that started it
        self.ok("advance", JOB, "build")
        self.assertEqual(self.comments(), [self.COMMENT])
        self.assert_next("build", "builder", "<header> Build round 2." + self.conflict())

    def test_feedback_as_old_as_the_decision_does_not_count(self):
        self.parked("approved", base=self.CONFLICT, pr=5)
        self.write("feedback-1.md", "# Feedback 1\n\nold\n")
        for name in ("feedback-1.md", "decision-1.md"):
            os.utime(self.d / name, (1000, 1000))
        self.ok("advance", JOB, "build")
        self.assertEqual((self.job_state()["stage"], self.comments()), ("build", [self.COMMENT]))

    def test_newer_feedback_keeps_the_feedback_path(self):
        self.parked("approved", pr=5)  # only behind, which a conflict round refuses
        self.write("feedback-1.md", "# Feedback 1\n\nnew\n")
        os.utime(self.d / "decision-1.md", (0, 0))
        self.ok("advance", JOB, "build")
        self.assertEqual((self.job_state()["stage"], self.comments()), ("build", []))

    def test_newer_feedback_on_a_conflict_git_cannot_mark_is_only_refused(self):
        self.unmarkable()
        self.write("feedback-1.md", "# Feedback 1\n\nnew\n")
        os.utime(self.d / "decision-1.md", (0, 0))
        self.assert_refused_unchanged("old.py", "then send the feedback again")

    def retried(self, call, also={}):
        """The first try fails on this gh call and keeps the conflict merge, which also conflicts in the branch's files
        `also`. Returns the head before it and that merge."""
        self.parked("approved", base={**self.CONFLICT, **dict.fromkeys(also, "x = 'main'\n")}, pr=5)
        if also:
            self.push(also)
        old, before = self.head(), self.job_bytes()
        self.fixtures["fail_once"] = [call]
        self.save_fixtures()
        self.assertNotEqual(self.job("advance", JOB, "build").returncode, 0)
        self.assertEqual(self.job_bytes(), before)
        kept = self.head()
        self.assertEqual(self.git("rev-parse", "HEAD^1", cwd=self.wt), old)
        return old, kept

    def test_a_try_that_failed_at_the_label_is_taken_up_on_its_merge(self):
        old, kept = self.retried(["issue", "edit"])
        self.assertEqual(self.comments(), [])
        self.ok("advance", JOB, "build")
        self.assertEqual(self.head(), kept)
        self.assert_conflict_round(old, old)
        self.assertEqual(self.comments(), [self.COMMENT])

    def test_a_try_that_failed_at_the_comment_leaves_one_comment(self):
        old, kept = self.retried(["pr", "comment"])
        self.assertEqual(len(self.comments()), 1)  # the call that failed
        self.ok("advance", JOB, "build")
        self.assertEqual(self.head(), kept)
        self.assert_conflict_round(old, old)
        self.assertEqual(self.comments()[1:], [self.COMMENT])

    def diverged(self, files, also={}):
        """A kept conflict merge, and a commit of files on origin's branch that the worktree lacks. Returns that commit,
        and the refusal the next try gets."""
        old, kept = self.retried(["issue", "edit"], also)
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        self.push(files)
        github = self.head()
        self.git("reset", "-q", "--hard", kept, cwd=self.wt)
        return github, self.assert_refused_unchanged("it has commits the worktree lacks").stderr

    def test_a_commit_made_on_github_after_a_kept_merge_brings_no_markers_to_origin(self):
        github, said = self.diverged({"github.py": "g = 1\n"})
        self.assertIn("conflict markers in app.py. While any file still holds markers, don't push: try again", said)
        merge = re.findall(r"`(git -C [^`]+)`", said)[0]
        self.assertEqual(self.run_cmd(["sh", "-c", merge], cwd=self.repo).returncode, 0)
        self.assertEqual(self.on_origin(), github)
        self.ok("advance", JOB, "build")
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"], state["round_head"]), ("build", 2, self.head()))
        self.assertEqual(self.on_origin(), github)
        self.assertEqual(self.comments(), [self.COMMENT])
        self.assert_next("build", "builder", "<header> Build round 2." + self.conflict())

    def test_the_merge_printed_after_a_kept_merge_commits_without_an_editor(self):
        github, said = self.diverged({"github.py": "g = 1\n"})
        kept, merge = self.head(), re.findall(r"`(git -C [^`]+)`", said)[0]
        terminal = ["env", "GIT_MERGE_AUTOEDIT=yes", "GIT_EDITOR=false"]  # git opens the editor, and it fails
        res = self.run_cmd([*terminal, "sh", "-c", merge], cwd=self.repo)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_no_merge_left()
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=self.wt).split()[1:], [kept, github])

    def test_the_steps_printed_after_a_kept_merge_settle_the_pr_when_every_marker_is_resolved(self):
        _, said = self.diverged({"app.py": "x = 2\n"})
        self.assertIn("Once you have resolved and committed them all, run `git -C ", said)
        merge, push = re.findall(r"`(git -C [^`]+)`", said)
        self.assertEqual(self.run_cmd(["sh", "-c", merge], cwd=self.repo).returncode, 1)
        self.commit(self.wt, {"app.py": "x = 'both'\n"})
        self.assertEqual(self.run_cmd(["sh", "-c", push], cwd=self.repo).returncode, 0)
        self.assertEqual(self.on_origin(), self.head())
        tree = self.run_cmd(["git", "merge-tree", "--write-tree", self.on_origin(), self.on_origin("main")], cwd=self.wt)
        self.assertEqual(tree.returncode, 0)  # the PR no longer conflicts
        self.assert_refused_unchanged(f"{BRANCH} doesn't conflict with origin/main")

    def test_the_refusal_names_every_file_an_earlier_try_left_markers_in(self):
        _, said = self.diverged({"github.py": "g = 1\n"}, also={"b.py": "b = 1\n"})
        self.assertIn("conflict markers in app.py, b.py. While", said)

    def test_a_kept_merge_gets_its_round_when_the_base_took_the_branchs_text(self):
        self.retried(["issue", "edit"])
        self.base_commit({"app.py": "x = 1\n"})
        self.ok("advance", JOB, "build")
        self.assertEqual((self.job_state()["stage"], self.job_state()["round"]), ("build", 2))
        self.assertEqual(self.comments(), [self.COMMENT])

    def test_a_kept_merge_resolved_on_origin_is_refused_as_not_conflicting(self):
        _, kept = self.retried(["issue", "edit"])
        self.push({"app.py": "x = 'both'\n"})
        self.git("reset", "-q", "--hard", kept, cwd=self.wt)
        self.assert_refused_unchanged(f"{BRANCH} doesn't conflict with origin/main", f"`job feedback {JOB}`")

    def test_a_kept_merge_takes_in_a_newer_base(self):
        old, kept = self.retried(["issue", "edit"])
        self.base_commit({"other.py": "y = 1\n"})
        self.ok("advance", JOB, "build")
        self.assert_conflict_round(kept, old)
        self.assertEqual((self.wt / "other.py").read_text(), "y = 1\n")

    def test_a_branch_that_does_not_conflict_is_refused(self):
        for base in ({}, {"other.py": "y = 1\n"}):
            with self.subTest(base=base):
                if base:
                    self.base_commit(base)
                else:
                    self.at("approved", pr=5)
                    self.write("decision-1.md", "APPROVE\n\nFine.\n")
                self.assert_refused_unchanged(f"{BRANCH} doesn't conflict with origin/main", f"`job feedback {JOB}`")

    def settled_on_github(self):
        """Origin's branch has a clean merge of the base that the worktree lacks, and main has a later commit that
        conflicts only without that merge. Returns the merge."""
        self.at("approved", pr=5)
        self.write("decision-1.md", "APPROVE\n\nFine.\n")
        old = self.head()
        self.base_commit({"app.py": "x = 1\n", "other.py": "y = 1\n"})  # the branch's own change, and one more
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        merge = self.head()
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        self.base_commit({"app.py": "x = 3\n"})
        tree = self.run_cmd(["git", "merge-tree", "--write-tree", "HEAD", "origin/main"], cwd=self.wt)
        self.assertEqual(tree.returncode, 1)  # the worktree alone conflicts
        return merge

    def test_a_branch_whose_merge_on_github_settled_the_conflict_is_refused(self):
        self.settled_on_github()
        self.git("update-ref", f"refs/remotes/origin/{BRANCH}", self.head(), cwd=self.wt)  # not fetched yet
        self.assert_refused_unchanged(f"{BRANCH} doesn't conflict with origin/main")

    def test_a_branch_deleted_on_origin_is_tested_in_the_worktree(self):
        merge = self.settled_on_github()
        self.git("push", "-q", "origin", "--delete", BRANCH, cwd=self.wt)
        self.git("update-ref", f"refs/remotes/origin/{BRANCH}", merge, cwd=self.wt)  # a delete made elsewhere
        old = self.head()
        self.ok("advance", JOB, "build")
        self.assert_conflict_round(old, "")

    def test_a_branch_that_conflicts_after_a_merge_on_github_gets_a_round_on_it(self):
        self.parked("approved", pr=5)
        old = self.head()
        self.git("merge", "-q", "--no-edit", self.on_origin("main"), cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        merge = self.head()
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        self.base_commit(self.CONFLICT)
        self.ok("advance", JOB, "build")
        self.assert_conflict_round(merge, merge)

    def test_a_missing_decision_is_refused(self):
        self.parked("approved", base=self.CONFLICT, pr=5)
        (self.d / "decision-1.md").unlink()
        self.assert_refused_unchanged("decision-1.md is missing from the job folder")

    def test_uncommitted_changes_leave_the_job_approved(self):
        self.parked("approved", base=self.CONFLICT, pr=5)
        (self.wt / "app.py").write_text("x = 'mine'\n")
        self.assert_refused_unchanged("the worktree has uncommitted changes")
        self.assertEqual((self.wt / "app.py").read_text(), "x = 'mine'\n")

    def test_a_commit_only_origin_has_leaves_the_job_approved(self):
        self.parked("approved", base=self.CONFLICT, pr=5)
        old = self.head()
        self.push({"github.py": "g = 1\n"})
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        self.assert_refused_unchanged("it has commits the worktree lacks")

    def test_an_untracked_file_in_the_way_leaves_the_job_approved(self):
        self.parked("approved", base={**self.CONFLICT, "other.py": "y = 1\n"}, pr=5)
        (self.wt / "other.py").write_text("mine\n")
        self.assert_refused_unchanged("untracked working tree files would be overwritten")
        self.assert_no_merge_left()

    def test_a_needs_human_job_is_not_moved(self):
        self.at("build", pr=5)
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.ok("advance", JOB)
        self.base_commit(self.CONFLICT)
        self.assert_refused_unchanged(f"use `job feedback {JOB}` to send a job back to the builder")

    def test_an_old_small_conflict_record_is_dropped(self):
        record = {"base": "a" * 40, "head": "b" * 40, "files": ["app.py"], "lines": 2, "small_lines": 20,
                  "merge": "c" * 40, "round": 1}
        self.parked("approved", base=self.CONFLICT, pr=5, small_conflict=record)
        self.ok("advance", JOB, "build")
        self.assertNotIn("small_conflict", self.job_state())
        self.assert_next("build", "builder", "<header> Build round 2." + self.conflict())

    def test_a_conflict_git_cannot_mark_goes_to_the_owner(self):
        self.unmarkable()
        old = self.head()
        res = self.job("advance", JOB, "build")
        self.assertNotEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"]), ("needs-human", 1))
        self.assertEqual(self.stages(), ["needs-human"])
        self.assertFalse((self.d / "round-2").exists())
        self.assertEqual((self.head(), self.on_origin()), (old, old))
        self.assert_no_merge_left()
        self.assertEqual(self.labels(),
                         [["--remove-label", "factory:approved"], ["--add-label", "factory:needs-human"]])
        [comment] = self.comments()
        self.assertTrue(comment.startswith("### Factory: conflict for the owner\n\n"), comment)
        self.assertIn("deleted or renamed it: old.py. From the main checkout, run `git -C ", comment)
        self.assertIn("then give any feedback, which starts the next round.", comment)
        self.assertNotIn("conflict markers", comment)
        self.assertNotIn("again", comment)
        for text in (comment, (self.d / "decision-1.md").read_text()):
            self.assertNotIn(str(self.tmp), text)
            self.assertIn(f"git -C .worktrees/{JOB} merge", text)

    def test_the_handover_names_the_files_an_earlier_try_left_markers_in(self):
        self.seeded({"old.py": "a = 1\n"})
        self.parked("approved", base=self.CONFLICT, pr=5)
        self.push({"old.py": "a = 2\n"})
        self.fixtures["fail_once"] = [["issue", "edit"]]
        self.save_fixtures()
        self.assertNotEqual(self.job("advance", JOB, "build").returncode, 0)  # keeps the merge, with markers in app.py
        self.base_commit({"old.py": None})
        self.assertNotEqual(self.job("advance", JOB, "build").returncode, 0)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        [comment] = self.comments()
        self.assertIn("renamed it: old.py. From", comment)
        self.assertIn("resolve the conflict and the conflict markers an earlier try left in app.py and commit it",
                      comment)

    def test_the_commands_in_the_handover_comment_bring_the_base_in(self):
        self.unmarkable()
        self.assertNotEqual(self.job("advance", JOB, "build").returncode, 0)
        merge, push = re.findall(r"`(git -C [^`]+)`", self.comments()[0])
        self.assertEqual(self.run_cmd(["sh", "-c", merge], cwd=self.repo).returncode, 1)
        self.commit(self.wt, {"old.py": "a = 'both'\n"})
        self.assertEqual(self.run_cmd(["sh", "-c", push], cwd=self.repo).returncode, 0)
        self.assertEqual(self.on_origin(), self.head())
        self.assertEqual(self.git("rev-parse", "HEAD^2", cwd=self.wt), self.on_origin("main"))
        self.ok("feedback", JOB, stdin="Go on.\n")
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"], state["round_head"]), ("build", 2, self.head()))


class WaitingNoMergeTest(Env):
    def test_merged_only_when_github_says_merged(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "OPEN")
        res = self.job("advance", JOB, "merged")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.set_pr(5, "MERGED")
        res = self.job("advance", JOB, "merged")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assert_no_merge_call()


if __name__ == "__main__":
    unittest.main()
