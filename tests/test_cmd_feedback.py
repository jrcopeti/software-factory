"""Tests of the `job feedback` command."""

import os
import re
import shutil
import unittest
from datetime import datetime

from tests.conflict_env import SEED, ConflictEnv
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
    """`job feedback` starts its round on the newest base, and refuses commits that only origin has."""

    def conflict(self):
        """The prompt's sentence on a conflict merge in app.py."""
        return (f" `job` merged {self.on_origin('main')[:7]} of origin/main and left conflict markers in app.py: "
                "resolve them by editing the files before the round's other work, and never run a merge.")

    BUILDER = ("<header> Build round 2. The user gave feedback: read feedback-1.md and address it, push, and update "
               "build.md for round 2.")

    def parked(self, stage="needs-human", base={"other.py": "y = 1\n"}, **fields):
        """A waiting job whose base moved on by a commit of these files, with origin/main stale in the checkout."""
        self.at(stage, owners=PROSE_OWNERS, **fields)
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        old = self.git("rev-parse", "origin/main")
        self.base_commit(base)
        self.git("update-ref", "refs/remotes/origin/main", old)

    def on_origin(self, ref=BRANCH):
        return self.run_cmd(["git", "rev-parse", "-q", "--verify", f"refs/heads/{ref}"], cwd=self.origin).stdout.strip()

    def assert_merges_the_base(self, old):
        """HEAD is a merge of origin's main into old, with both trees."""
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=self.wt).split()[1:],
                         [old, self.on_origin("main")])
        self.assertEqual((self.wt / "other.py").read_text(), "y = 1\n")

    def assert_no_merge_left(self):
        res = self.run_cmd(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=self.wt)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no", cwd=self.wt), "")

    def assert_refused_unchanged(self, says, text="Go on.\n"):
        """job feedback refuses with says and starts nothing: same HEAD, origin branch, job files and gh state."""
        def state():
            files = sorted(p for p in self.d.rglob("*") if p.name != ".lock")
            return self.head(), self.on_origin(), self.job_bytes(), self.events(), files
        before = state()
        res = self.job("feedback", JOB, stdin=text)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn(says, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(state(), before)
        self.assertNotIn(["issue", "edit"], [c[:2] for c in self.gh_calls()])
        return res

    def starts_on_a_pushed_merge(self, stage):
        self.parked(stage, pr=5)
        self.set_checks(1)  # a gate would fail and write checks.md
        old, keys = self.head(), set(self.job_state())
        self.ok("feedback", JOB, stdin="Go on.\n")
        state = self.job_state()
        self.assertEqual((state["stage"], state["round"], state["round_head"]), ("build", 2, self.head()))
        self.assert_merges_the_base(old)
        self.assertEqual(self.on_origin(), self.head())
        self.assertEqual(list(self.d.glob("round-*/checks.md")), [])
        self.assertEqual(set(state) - keys, {"last_picked", "tokens"})  # what every new round saves
        self.assert_next("build", "builder", self.BUILDER)

    def test_feedback_on_a_needs_human_job_behind_the_base_starts_on_a_pushed_merge(self):
        self.starts_on_a_pushed_merge("needs-human")

    def test_feedback_on_an_approved_job_behind_the_base_starts_on_a_pushed_merge(self):
        self.starts_on_a_pushed_merge("approved")

    def test_feedback_on_a_branch_with_the_newest_base_adds_no_merge(self):
        self.parked(pr=5)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=self.wt)
        head = self.head()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.job_state()["round_head"], self.head()), (head, head))

    def test_a_local_commit_is_not_pushed_when_the_branch_has_the_newest_base(self):
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        pushed = self.head()
        self.commit(self.wt, {"mine.py": "z = 1\n"})
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.job_state()["round_head"], self.on_origin()), (self.head(), pushed))

    def test_prose_feedback_on_a_branch_only_behind_goes_to_the_prose_writer_on_the_merge(self):
        self.parked(pr=5)
        old = self.head()
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        self.assert_merges_the_base(old)
        self.assertEqual((self.job_state()["stage"], self.job_state()["round_head"]), ("prose", self.head()))

    def assert_on_a_conflict_merge(self, old, pushed):
        """The round starts on a merge of origin's main into old, with no merge left and origin at pushed."""
        self.assertEqual((self.job_state()["stage"], self.job_state()["round_head"]), ("build", self.head()))
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=self.wt).split()[1:],
                         [old, self.on_origin("main")])
        self.assertEqual(self.on_origin(), pushed)
        self.assert_no_merge_left()

    def test_a_conflict_in_a_file_both_sides_added_starts_the_round_on_a_conflict_merge(self):
        self.parked(pr=5, base={"app.py": "x = 'main'\n", "other.py": "y = 1\n"})
        old = self.head()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_on_a_conflict_merge(old, old)
        self.assertEqual((self.wt / "app.py").read_text(),
                         "<<<<<<< HEAD\nx = 1\n=======\nx = 'main'\n>>>>>>> origin/main\n")
        self.assertEqual((self.wt / "other.py").read_text(), "y = 1\n")
        self.assertIn("Merge remote-tracking branch 'origin/main'", self.git("log", "-1", "--format=%s", cwd=self.wt))
        self.assert_next("build", "builder", self.BUILDER + self.conflict())

    def test_a_conflict_in_a_file_both_sides_changed_starts_the_round_on_a_conflict_merge(self):
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, {"old.py": "a = 1\n"})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.parked(pr=5)
        self.push({"old.py": "a = 2\n"})
        self.base_commit({"old.py": "a = 3\n"})
        old = self.head()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_on_a_conflict_merge(old, old)
        self.assert_next("build", "builder", self.BUILDER + self.conflict().replace("app.py", "old.py"))

    def unmarkable(self, name, ours, theirs):
        """Both sides change name, which main had, in a way git leaves without markers, beside a conflict it can
        mark. The owner does what the refusal prints, and the feedback then starts the round."""
        seed = self.make_worktree("seed", "test/seed")
        (seed / name).write_bytes(b"\0one\n")
        self.commit(seed, {})
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        self.parked(pr=5, base={"app.py": "x = 'main'\n"})
        for tree, data in ((self.wt, ours), (seed, theirs)):
            if data is None:
                (tree / name).unlink()
            else:
                (tree / name).write_bytes(data)
        self.push({})
        self.base_commit({})
        res = self.assert_refused_unchanged(f"deleted or renamed it: {name}. Run `git -C {self.wt} merge --no-edit "
                                            "origin/main`, resolve the conflict and commit it, run")
        self.assert_no_merge_left()
        merge, push = re.findall(r"`(git -C [^`]+)`", res.stderr)
        self.assertEqual(self.run_cmd(["sh", "-c", merge], cwd=self.tmp).returncode, 1)
        (self.wt / name).write_bytes(b"\0both\n")
        self.commit(self.wt, {"app.py": "x = 'both'\n"})
        self.assertEqual(self.run_cmd(["sh", "-c", push], cwd=self.tmp).returncode, 0)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.job_state()["round_head"], self.on_origin()), (self.head(), self.head()))
        self.assert_next("build", "builder", self.BUILDER)

    def test_a_conflict_with_a_file_the_base_deleted_starts_no_round(self):
        self.unmarkable("data.bin", b"\0two\n", None)

    def test_a_deleted_file_whose_own_text_holds_a_marker_starts_no_round(self):
        self.unmarkable("notes.md", b"<<<<<<< HEAD\n", None)

    def test_a_conflict_with_a_file_the_branch_deleted_starts_no_round(self):
        self.unmarkable("data.bin", None, b"\0two\n")

    def test_a_conflict_in_a_binary_file_starts_no_round(self):
        self.unmarkable("data.bin", b"\0two\n", b"\0three\n")

    def seeded(self, files):
        """The seed worktree, with these files pushed to main before the branch starts."""
        seed = self.make_worktree("seed", "test/seed")
        self.commit(seed, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=seed)
        return seed

    def test_a_file_each_side_renamed_differently_starts_no_round(self):
        lines = [f"line {i}\n" for i in range(12)]
        self.seeded({"old.py": "".join(lines)})
        self.parked(pr=5)
        self.push({"old.py": None, "ours.py": "".join(["ours\n", *lines[1:]])})
        self.base_commit({"old.py": None, "theirs.py": "".join(["base\n", *lines[1:]])})
        res = self.assert_refused_unchanged("deleted or renamed it: ")
        for name in ("old.py", "ours.py", "theirs.py"):
            self.assertIn(name, res.stderr)
        self.assert_no_merge_left()

    def test_a_conflict_in_a_symlink_starts_no_round(self):
        seed = self.seeded({"one.py": "a = 1\n"})
        self.parked(pr=5)
        for tree, target in ((self.wt, "nowhere"), (seed, "app.py")):
            (tree / "link").symlink_to(target)
        self.push({})
        self.base_commit({})
        self.assert_refused_unchanged("deleted or renamed it: link. Run")
        self.assert_no_merge_left()

    def test_a_conflict_the_conflict_test_does_not_see_starts_no_round(self):
        lines = [f"line {i}\n" for i in range(12)]
        self.seeded({"old.py": "".join(lines)})
        self.parked(pr=5)
        self.push({"old.py": None, "new.py": "".join(["ours\n", *lines[1:]])})
        self.base_commit({"old.py": None, "new.py": "".join([*lines[:-1], "base\n"])})
        self.git("config", f"branch.{BRANCH}.mergeOptions", "-X no-renames", cwd=self.wt)
        self.assert_refused_unchanged(f"merging origin/main into {BRANCH} failed: ")
        self.assert_no_merge_left()

    def test_the_prompt_names_the_merged_base_after_a_later_merge_of_origins_branch(self):
        self.parked(pr=5)
        self.push({"README.md": "# Ours\n"})
        self.base_commit({"README.md": "# Base\n"})
        self.fixtures["fail"] = [["issue", "edit"]]  # the label call fails, so the conflict merge is kept
        self.save_fixtures()
        self.assertNotEqual(self.job("feedback", JOB, stdin="Go on.\n").returncode, 0)
        self.fixtures["fail"] = []
        self.save_fixtures()
        self.git("checkout", "-q", "--detach", f"origin/{BRANCH}", cwd=self.wt)
        self.commit(self.wt, {"github.py": "g = 1\n"})
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        self.git("checkout", "-q", BRANCH, cwd=self.wt)
        self.assertEqual(self.run_printed(self.job("feedback", JOB, stdin="Go on.\n")).returncode, 0)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.read_merged_base()
        self.assertEqual(self.merged_base, self.on_origin("main")[:7])
        self.write("build.md", "STATUS: READY\n\n# Build\n")
        self.ok("brief-add", JOB, "README.md", "the title was Ours")
        self.take_base_version("README.md")
        self.assert_next("prose", "prose-writer", "<header> Prose round 2.")

    def settled_before(self, autoupdate):
        """Feedback on a conflict whose resolution git recorded, with this rerere.autoupdate."""
        self.git("config", "rerere.enabled", "true", cwd=self.repo)
        self.git("config", "rerere.autoupdate", autoupdate, cwd=self.repo)
        self.parked(pr=5, base={"app.py": "x = 'main'\n"})
        self.git("fetch", "-q", "origin", cwd=self.wt)
        old = self.head()
        self.assertEqual(self.run_cmd(["git", "merge", "origin/main"], cwd=self.wt).returncode, 1)
        self.commit(self.wt, {"app.py": "x = 'both'\n"})  # git records the resolution, and its merge is undone
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_on_a_conflict_merge(old, old)
        self.assertIn("<<<<<<< HEAD\n", (self.wt / "app.py").read_text())
        self.assert_next("build", "builder", self.BUILDER + self.conflict())

    def test_a_conflict_git_settled_before_still_gets_its_markers(self):
        self.settled_before("false")

    def test_a_conflict_git_settled_and_staged_before_still_gets_its_markers(self):
        self.settled_before("true")

    def test_a_hook_that_refuses_the_conflict_merge_refuses_the_feedback(self):
        self.parked(pr=5, base={"app.py": "x = 'main'\n"})
        hooks = self.tmp / "hooks"
        hooks.mkdir()
        (hooks / "pre-commit").write_text("#!/bin/sh\necho 'no markers here' >&2\nexit 1\n")
        (hooks / "pre-commit").chmod(0o755)
        self.git("config", "core.hooksPath", str(hooks), cwd=self.wt)
        self.assert_refused_unchanged("no markers here")
        self.assert_no_merge_left()

    def test_an_untracked_file_in_the_way_of_a_merge_that_conflicts_refuses(self):
        self.parked(pr=5, base={"app.py": "x = 'main'\n", "other.py": "y = 1\n"})
        (self.wt / "other.py").write_text("mine\n")
        self.assert_refused_unchanged("untracked working tree files would be overwritten")
        self.assertEqual((self.wt / "other.py").read_text(), "mine\n")
        self.assert_no_merge_left()

    def test_a_conflict_merge_of_a_refused_try_is_kept_and_stays_off_origin(self):
        self.parked(pr=5, base={"app.py": "x = 'main'\n"})
        old = self.head()
        self.fixtures["fail"] = [["issue", "edit"]]
        self.save_fixtures()
        self.assertNotEqual(self.job("feedback", JOB, stdin=PROSE_ITEMS).returncode, 0)
        self.assertEqual((self.job_state()["stage"], list(self.d.glob("feedback-*.md"))), ("needs-human", []))
        kept = self.head()
        self.assertNotEqual(kept, old)
        self.fixtures["fail"] = []
        self.save_fixtures()
        self.base_commit({"other.py": "y = 1\n"})  # merges cleanly on top of the markers
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        self.assert_on_a_conflict_merge(kept, old)
        self.assert_next("build", "builder", self.BUILDER + self.conflict())

    def test_markers_in_a_file_the_base_then_renamed_are_named_in_the_prompt(self):
        self.base_renames_a_marked_file("old.py", "new.py")
        self.assertIn(f"`job` merged {self.merged_base} of origin/main and left conflict markers in new.py:",
                      self.job("next", JOB).stdout)

    def test_markers_in_a_file_the_base_then_renamed_stay_off_origin(self):
        pushed = self.base_renames_a_marked_file("old.py", "new.py")
        self.assertEqual(self.on_origin(), pushed)

    def test_the_conflict_sentence_comes_before_the_failed_gates(self):
        self.parked(pr=5, base={"app.py": "x = 'main'\n"})
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nwhich one?\n")
        self.ok("advance", JOB)
        self.checks("FAIL", 2)
        self.ok("feedback", JOB, stdin="Both.\n")
        self.assert_next("build", "builder", self.BUILDER.replace("round 2", "round 3").replace("feedback-1", "feedback-2")
                         + self.conflict() + GATE_FAILED.replace("round-1", "round-2"))

    def test_prose_feedback_on_a_conflicting_branch_goes_to_the_builder(self):
        self.parked(pr=5, base={"app.py": "x = 'main'\n"})
        self.ok("feedback", JOB, stdin=PROSE_ITEMS)
        state = self.job_state()
        self.assertEqual(state["stage"], "build")
        self.assertEqual([(e["round"], e["path"]) for e in state["brief_add"]], [(2, "README.md"), (2, "README.md")])
        self.assert_next("build", "builder", self.BUILDER + self.conflict())

    def test_a_script_merge_after_a_failed_gate_adds_no_gate_sentence(self):
        self.parked(pr=5)
        self.checks("FAIL")
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_next("build", "builder", self.BUILDER)

    def test_a_declined_push_undoes_the_merge(self):
        self.parked(pr=5)
        hook = self.origin / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assert_refused_unchanged("push origin")
        self.assertFalse((self.wt / "other.py").exists())
        hook.unlink()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.on_origin(), self.job_state()["round_head"])

    def test_a_push_that_landed_but_reported_failure_is_taken_in_next_time(self):
        self.parked(pr=5)
        old, before = self.head(), self.job_bytes()
        fake = self.tmp / "fakebin" / "git"
        fake.write_text(f'#!/bin/sh\n"{shutil.which("git")}" "$@" || exit $?\n'
                        'if [ "$1" = push ]; then echo "the remote end hung up" >&2; exit 128; fi\n')
        fake.chmod(0o755)
        res = self.job("feedback", JOB, stdin="Go on.\n")
        fake.unlink()
        self.assertIn("the remote end hung up", res.stderr)
        self.assertEqual((self.head(), self.job_bytes(), list(self.d.glob("feedback-*.md"))), (old, before, []))
        landed = self.on_origin()
        self.assertNotEqual(landed, old)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.job_state()["round_head"], self.head(), self.on_origin()), (landed, landed, landed))

    def test_uncommitted_changes_refuse(self):
        self.parked(pr=5)
        (self.wt / "app.py").write_text("x = 2\n")
        self.assert_refused_unchanged("the worktree has uncommitted changes")
        self.assertEqual((self.wt / "app.py").read_text(), "x = 2\n")

    def test_an_unfinished_merge_is_refused_and_not_aborted(self):
        self.parked(pr=5)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        self.git("merge", "-q", "--no-commit", "-s", "ours", "origin/main", cwd=self.wt)  # no file differs from HEAD
        self.assert_refused_unchanged("the worktree has uncommitted changes")
        self.assertEqual(self.git("rev-parse", "MERGE_HEAD", cwd=self.wt), self.on_origin("main"))

    def test_an_untracked_file_in_the_way_of_the_merge_refuses(self):
        self.parked(pr=5)
        (self.wt / "other.py").write_text("mine\n")
        self.assert_refused_unchanged("untracked working tree files would be overwritten")
        self.assertEqual((self.wt / "other.py").read_text(), "mine\n")
        self.assert_no_merge_left()

    def test_an_untracked_file_elsewhere_does_not_refuse(self):
        self.parked(pr=5)
        (self.wt / "notes.txt").write_text("mine\n")
        self.ok("feedback", JOB, stdin="Go on.\n")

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

    def from_github(self, *steps):
        """Run these git steps in the worktree of a needs-human job whose base moved on, push the result to the
        PR branch and put the worktree back. Returns the commit that only origin has."""
        self.parked(pr=5)
        self.git("fetch", "-q", "origin", cwd=self.wt)
        old = self.head()
        for step in steps:
            self.git(*step, cwd=self.wt)
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)
        tip = self.head()
        self.git("reset", "-q", "--hard", old, cwd=self.wt)
        self.git("update-ref", f"refs/remotes/origin/{BRANCH}", old)  # nothing has fetched it yet
        return tip

    MERGE = ("merge", "-q", "--no-edit", "origin/main")
    EDIT = ("commit", "-q", "--allow-empty", "-m", "by hand")

    def test_a_clean_base_merge_made_on_github_is_taken_in(self):
        merge = self.from_github(self.MERGE)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual((self.job_state()["round_head"], self.head(), self.on_origin()), (merge, merge, merge))

    def test_a_clean_base_merge_made_on_github_refuses_when_the_worktree_has_commits_of_its_own(self):
        merge = self.from_github(self.MERGE)
        self.commit(self.wt, {"mine.py": "z = 1\n"})
        mine = self.head()
        res = self.assert_refused_unchanged("the worktree has commits that aren't on origin")
        self.assertEqual(self.run_printed(res).returncode, 0)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.job_state()["round_head"], self.on_origin())
        for commit in (merge, mine):
            self.git("merge-base", "--is-ancestor", commit, "HEAD", cwd=self.wt)

    def test_an_older_clean_base_merge_is_kept_when_the_push_of_the_newer_one_fails(self):
        github = self.from_github(self.MERGE)
        self.base_commit({"newer.py": "z = 1\n"})
        before, hook = self.job_bytes(), self.origin / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertNotEqual(self.job("feedback", JOB, stdin="Go on.\n").returncode, 0)
        self.assertEqual((self.head(), self.on_origin(), self.job_bytes()), (github, github, before))
        hook.unlink()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_merges_the_base(github)
        self.assertEqual((self.job_state()["round_head"], self.on_origin()), (self.head(), self.head()))

    def assert_takes_the_printed_command(self, tip):
        res = self.assert_refused_unchanged(f"`git -C {self.wt} merge --ff-only origin/{BRANCH}`")
        self.assertEqual(self.run_printed(res).returncode, 0)
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertEqual(self.git("merge-base", tip, "HEAD", cwd=self.wt), tip)

    def test_a_plain_commit_only_on_origin_refuses(self):
        self.assert_takes_the_printed_command(self.from_github(self.EDIT))

    def test_a_plain_commit_under_a_clean_merge_refuses(self):
        self.assert_takes_the_printed_command(self.from_github(self.EDIT, self.MERGE))

    def test_a_base_merge_edited_by_hand_refuses(self):
        self.assert_takes_the_printed_command(self.from_github(
            ("merge", "-q", "--no-commit", "origin/main"), ("rm", "-q", "-f", "other.py"), ("commit", "-q", "--no-edit")))

    def test_a_merge_of_another_branch_refuses(self):
        self.assert_takes_the_printed_command(self.from_github(
            ("checkout", "-q", "-b", "side", "origin/main"), self.EDIT, ("checkout", "-q", BRANCH),
            ("merge", "-q", "--no-edit", "side")))

    def test_a_merge_of_the_base_and_another_branch_refuses(self):
        self.assert_takes_the_printed_command(self.from_github(
            ("branch", "-q", "side", "HEAD"), ("checkout", "-q", "side"), self.EDIT, ("checkout", "-q", BRANCH),
            ("merge", "-q", "--no-edit", "--no-ff", "origin/main", "side")))

    def test_a_conflict_settled_on_github_is_taken_in_by_hand(self):
        self.at("needs-human", pr=5)
        self.write("decision-1.md", "ESCALATE\n\nThe owner decides.\n")
        merge = self.merge_on_github()
        self.assertIn(f"`git -C {self.wt} merge --ff-only origin/{BRANCH}`", self.job("sync-base", JOB).stderr)
        res = self.assert_refused_unchanged(f"`git -C {self.wt} merge --ff-only origin/{BRANCH}`")
        self.assertEqual(self.run_printed(res).returncode, 0)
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

    def test_feedback_on_a_job_with_no_pr_names_the_commits_only_origin_has(self):
        self.at("build")
        self.write("build.md", "STATUS: BLOCKED\n\n## Blocked\nI need other.py from main\n")
        self.ok("advance", JOB)
        merge = self.merge_on_github()
        res = self.job("feedback", JOB, stdin="It is there now.\n")
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual(self.run_printed(res).returncode, 0)
        self.ok("feedback", JOB, stdin="It is there now.\n")
        self.assertEqual(self.job_state()["round_head"], merge)
        self.ready_build(2)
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

    def test_feedback_on_a_job_with_no_pr_pushes_the_merge_to_its_branch(self):
        self.parked()
        old = self.head()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_merges_the_base(old)
        self.assertEqual((self.job_state()["round_head"], self.on_origin()), (self.head(), self.head()))

    def test_feedback_on_a_job_with_no_branch_on_origin_keeps_the_merge_in_the_worktree(self):
        self.parked()
        self.git("push", "-q", "origin", "--delete", BRANCH, cwd=self.wt)
        self.git("update-ref", f"refs/remotes/origin/{BRANCH}", self.on_origin("main"))  # left from an older push
        old = self.head()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assert_merges_the_base(old)
        self.assertEqual((self.job_state()["stage"], self.job_state()["round_head"]), ("build", self.head()))
        self.assertEqual(self.on_origin(), "")


class FeedbackOnASmallConflictTest(ConflictEnv):
    """`job feedback` on a job whose small conflict was never settled: the builder's round settles it."""

    def setUp(self):
        super().setUp()
        self.push_to_main(SEED)
        self.wt = self.at_small_conflict()
        self.d = self.job_dir(JOB)

    def ok(self, *args, stdin=None):
        res = self.job(*args, stdin=stdin)
        self.assertEqual(res.returncode, 0, res.stderr)

    def push(self):
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", cwd=self.wt)

    def assert_round_two_reaches_review(self):
        """A READY build of round 2 goes to its own gate and, once that passes, to review."""
        self.push()
        self.write_records()
        (self.d / "build.md").write_text("STATUS: READY\n\n# Build\n")
        self.ok("advance", JOB)
        self.assertIn(f"run: {GATE}\n", self.job("next", JOB).stdout)
        head = self.git("rev-parse", "HEAD", cwd=self.wt)
        (self.d / "round-2" / "checks.md").write_text(f"GATE: PASS\nCOMMIT: {head}\n")
        self.ok("advance", JOB)
        self.assertEqual(self.job_state()["stage"], "review")

    def assert_builder_settles_it(self):
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.assertIn("left conflict markers in notes.txt", self.job("next", JOB).stdout)
        self.commit(self.wt, {"notes.txt": "a\nmine\ntheirs\n"})
        self.assert_round_two_reaches_review()

    def test_an_approved_job_goes_through_the_builders_round(self):
        self.assert_builder_settles_it()

    def test_a_job_sent_to_the_owner_goes_through_the_builders_round(self):
        self.assertNotEqual(self.job("sync-base", JOB).returncode, 0)  # no second resolver for the same base
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assert_builder_settles_it()

    def test_a_conflict_the_owner_settled_by_hand_does_not_hold_the_round(self):
        self.assertNotEqual(self.job("sync-base", JOB).returncode, 0)
        self.resolve(self.wt, {"notes.txt": "a\nmine\ntheirs\n"})
        self.push()
        self.ok("feedback", JOB, stdin="Go on.\n")
        self.commit(self.wt, {"notes.txt": "a\nboth\n"})
        self.assert_round_two_reaches_review()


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

    def test_a_merge_made_when_the_round_starts_names_every_reviewer(self):
        self.reviewed_round("needs-human")
        self.base_commit({"other.py": "y = 1\n"})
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
