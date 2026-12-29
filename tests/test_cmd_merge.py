import json
import unittest
from pathlib import Path

from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
GREEN = {"status": "COMPLETED", "conclusion": "SUCCESS"}
IN_PROGRESS = {"status": "IN_PROGRESS", "conclusion": ""}
CONFIG = json.loads((Path(__file__).resolve().parents[1] / "factory" / "config.json").read_text())


class MergeTest(Env):
    def at_approved(self, enabled=True, checks=(GREEN,), stage="approved", files=None, **config):
        """An approved job with PR 5, its branch pushed with an upstream and one commit on it."""
        if enabled is not None:
            config["auto_merge"] = {"enabled": enabled}
        if config:
            self.set_config(**config)
        self.add_issue(1, "Add dark mode to the app")
        wt = self.make_worktree(JOB, BRANCH)
        self.commit(wt, files or {"notes.txt": "mine\n"})
        self.git("push", "-q", "-u", "origin", BRANCH, cwd=wt)
        self.write_job(stage=stage, branch=BRANCH, round=1, pr=5, worktree=str(wt))
        (self.job_dir(JOB) / "round-1").mkdir()
        self.write_checks(self.git("rev-parse", "HEAD", cwd=wt))
        self.set_pr(5, checks=checks)
        return wt

    def write_checks(self, commit):
        """The round's checks.md, as a gate that passed on commit leaves it."""
        (self.job_dir(JOB) / "round-1" / "checks.md").write_text(f"GATE: PASS\nCOMMIT: {commit}\n")

    def push_to_main(self, files):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        self.git("fetch", "-q", "origin")

    def assert_refused(self, *words, arg=JOB):
        before = self.job_bytes()
        res = self.job("merge", arg)
        self.assertNotEqual(res.returncode, 0)
        for word in words:
            self.assertIn(word, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(self.job_bytes(), before)
        self.assert_no_merge_call()

    def large(self, who):
        """A file body with more lines than conflicts.small_lines, so two of them conflict largely."""
        return "".join(f"{who}{i}\n" for i in range(CONFIG["conflicts"]["small_lines"] + 10))

    def merge_calls(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "merge"]]

    # ---- refusals

    def test_disabled_refuses(self):
        self.at_approved(enabled=False)
        self.assert_refused("auto_merge")

    def test_missing_auto_merge_block_refuses(self):
        self.at_approved(enabled=None)
        self.assert_refused("auto_merge")

    def test_missing_enabled_key_refuses(self):
        self.at_approved(enabled=None, auto_merge={})
        self.assert_refused("auto_merge")

    def test_failing_check_refuses(self):
        self.at_approved(checks=[GREEN, {"status": "COMPLETED", "conclusion": "FAILURE"}])
        self.assert_refused("has a failing check")

    def test_failing_status_context_refuses(self):
        self.at_approved(checks=[{"state": "FAILURE"}])
        self.assert_refused("has a failing check")

    def test_pending_check_refuses(self):
        self.at_approved(checks=[GREEN, IN_PROGRESS])
        self.assert_refused("no checks yet, or one is still pending")

    def test_no_checks_refuses(self):
        self.at_approved(checks=[])
        self.assert_refused("no checks yet, or one is still pending")

    def test_added_protected_file_refuses(self):
        self.at_approved(files={".github/workflows/new.yml": "name: new\n"})
        self.assert_refused(".github/workflows/new.yml")

    def test_changed_protected_file_refuses(self):
        self.at_approved(files={".githooks/pre-commit": "#!/bin/sh\nexit 0\n"})
        self.assert_refused(".githooks/pre-commit")

    def test_escalate_file_refuses(self):
        self.at_approved(files={".claude/agents/x.md": "x\n"})
        self.assert_refused(".claude/agents/x.md")

    def test_empty_escalate_paths_refuses(self):
        self.at_approved(escalate_paths=[])
        self.assert_refused("escalate_paths")

    def test_missing_escalate_paths_refuses(self):
        self.at_approved()
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        del config["escalate_paths"]
        path.write_text(json.dumps(config))
        self.assert_refused("escalate_paths")

    def test_not_approved_refuses(self):
        for stage in ("review", "needs-human", "merged"):
            with self.subTest(stage=stage):
                self.write_job(stage=stage, pr=5)
                self.set_config(auto_merge={"enabled": True})
                self.set_pr(5, checks=[GREEN])
                res = self.job("merge", JOB)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("not approved", res.stderr)
                self.assertEqual(self.job_state()["stage"], stage)
                self.assert_no_merge_call()

    def seed_docs(self):
        self.set_config(escalate_paths=["docs/*"], auto_merge={"enabled": True})
        self.push_to_main({"docs/old.md": "some content\nmore\n"})

    def test_deleted_match_refuses(self):
        self.seed_docs()
        wt = self.at_approved(enabled=None, files={"docs/old.md": None})
        self.assertFalse((wt / "docs" / "old.md").exists())
        self.assert_refused("docs/old.md")

    def test_rename_out_of_match_refuses(self):
        self.seed_docs()
        wt = self.make_worktree(JOB, BRANCH)
        self.git("mv", "docs/old.md", "moved.md", cwd=wt)
        self.git("commit", "-q", "-m", "mv", cwd=wt)
        self.git("push", "-q", "-u", "origin", BRANCH, cwd=wt)
        self.write_job(stage="approved", branch=BRANCH, round=1, pr=5, worktree=str(wt))
        self.add_issue(1, "Add dark mode to the app")
        self.set_pr(5, checks=[GREEN])
        self.assert_refused("docs/old.md")

    def test_rename_into_match_refuses(self):
        self.set_config(escalate_paths=["docs/*"], auto_merge={"enabled": True})
        self.push_to_main({"old.md": "some content\nmore\n"})
        wt = self.make_worktree(JOB, BRANCH)
        (wt / "docs").mkdir()
        self.git("mv", "old.md", "docs/new.md", cwd=wt)
        self.git("commit", "-q", "-m", "mv", cwd=wt)
        self.git("push", "-q", "-u", "origin", BRANCH, cwd=wt)
        self.write_job(stage="approved", branch=BRANCH, round=1, pr=5, worktree=str(wt))
        self.add_issue(1, "Add dark mode to the app")
        self.set_pr(5, checks=[GREEN])
        self.assert_refused("docs/new.md")

    # ---- success

    def test_success_merges_once(self):
        wt = self.at_approved(checks=[GREEN, {"status": "COMPLETED", "conclusion": "SKIPPED"}, {"state": "SUCCESS"}])
        main_before = self.git("rev-parse", "origin/main")
        head = self.git("rev-parse", "HEAD", cwd=wt)
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.merge_calls(), [["pr", "merge", "5", "--merge", "--match-head-commit", head]])
        self.assertTrue(any(c[:3] == ["pr", "comment", "5"] and "auto_merge" in c[-1] for c in self.gh_calls()))
        self.assertEqual(self.job_state()["merged_by"], "factory")
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assertEqual(self.git("rev-parse", "origin/main"), main_before)
        queue = self.job("queue")
        self.assertEqual(queue.returncode, 0, queue.stderr)
        self.assertEqual(self.job_state()["merged_by"], "factory")
        summary = self.job("summary")
        self.assertIn("factory", summary.stdout)

    def assert_merges_by(self, arg):
        wt = self.at_approved()
        self.add_issue(1, "PRW-23-Add dark mode to the app")
        head = self.git("rev-parse", "HEAD", cwd=wt)
        res = self.job("merge", arg)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.merge_calls(), [["pr", "merge", "5", "--merge", "--match-head-commit", head]])
        self.assertEqual(self.job_state()["stage"], "merged")

    def test_merge_takes_the_issue_number(self):
        self.assert_merges_by("1")

    def test_merge_takes_an_uppercase_step_name(self):
        self.assert_merges_by("PRW-23")

    def test_merge_takes_a_lowercase_step_name(self):
        self.assert_merges_by("prw-23")

    def test_a_step_name_keeps_the_refusals(self):
        self.at_approved(enabled=False)
        self.add_issue(1, "PRW-23-Add dark mode to the app")
        for arg in ("PRW-23", "prw-23"):
            self.assert_refused("auto_merge", arg=arg)
        self.set_config(auto_merge={"enabled": True})
        self.set_pr(5, checks=[GREEN, IN_PROGRESS])
        self.assert_refused("still pending", arg="PRW-23")

    def test_failed_comment_after_merge_still_records_the_merge(self):
        self.at_approved()
        self.fixtures["fail"] = [["pr", "comment"]]
        self.save_fixtures()
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(self.merge_calls()), 1)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assertEqual(self.job_state()["merged_by"], "factory")

    def test_behind_branch_is_merged_gated_and_pushed(self):
        wt = self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        main = self.git("rev-parse", "origin/main")
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        # the branch is deleted from origin once merged: read it as it was when gh was asked to merge
        refs = dict(l.split() for l in (self.gh_dir / "origin-at-merge.txt").read_text().splitlines())
        tip = refs[f"refs/heads/{BRANCH}"]
        parents = self.git("rev-list", "--parents", "-n", "1", tip, cwd=self.origin).split()
        self.assertEqual(len(parents), 3, "HEAD of the pushed branch isn't a merge commit")
        self.assertIn(main, parents)
        self.assertEqual(refs["refs/heads/main"], main)
        self.assertEqual(self.git("rev-parse", "main", cwd=self.origin), main)
        checks = (self.job_dir(JOB) / "round-1" / "checks.md").read_text()
        self.assertIn("GATE: PASS", checks)
        self.assertIn(f"COMMIT: {parents[0]}", checks)
        self.assertEqual(len(self.merge_calls()), 1)
        self.assertEqual(self.merge_calls()[0][-1], parents[0])
        rechecks = [c for c in self.gh_calls() if c[:2] == ["pr", "view"] and "statusCheckRollup" in c]
        self.assertEqual(len(rechecks), 2, "checks must be read again after the sync push")
        self.assertEqual(self.job_state()["stage"], "merged")

    def test_remote_branch_ahead_of_local_refuses(self):
        self.at_approved()
        other = self.make_worktree("other", "test/other")
        self.git("fetch", "-q", "origin", BRANCH, cwd=other)
        self.git("checkout", "-q", "-B", "test/other", f"origin/{BRANCH}", cwd=other)
        self.commit(other, {".githooks/pre-commit": "x\n"})
        self.git("push", "-q", "origin", f"test/other:{BRANCH}", cwd=other)
        self.assert_refused("isn't the local HEAD")

    def test_sync_push_names_the_job_branch(self):
        wt = self.at_approved()
        self.git("branch", f"--set-upstream-to=origin/main", cwd=wt)
        self.push_to_main({"other.txt": "theirs\n"})
        main = self.git("rev-parse", "origin/main")
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.git("rev-parse", "main", cwd=self.origin), main)

    def test_conflict_goes_to_needs_human(self):
        wt = self.at_approved(files={"notes.txt": self.large("mine")})
        self.push_to_main({"notes.txt": self.large("theirs")})
        res = self.job("merge", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertFalse((wt / ".git").is_dir() and (wt / ".git" / "MERGE_HEAD").exists())
        self.assertEqual(self.git("rev-list", "--merges", "--count", "HEAD", cwd=wt), "0")
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertTrue((self.job_dir(JOB) / "decision-1.md").read_text().startswith("ESCALATE"))
        self.assert_no_merge_call()

    def test_a_large_conflict_with_no_checks_goes_to_needs_human(self):
        self.at_approved(checks=[], files={"notes.txt": self.large("mine")})
        self.push_to_main({"notes.txt": self.large("theirs")})
        res = self.job("merge", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertNotEqual(res.returncode, 3)
        self.assertNotIn("SMALL-CONFLICT", res.stdout)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertNotIn("small_conflict", self.job_state())
        self.assert_no_merge_call()

    # ---- a conflicting PR gets no checks from GitHub

    def conflicting(self, checks=(), files=None):
        """An approved PR whose files conflict with a new commit on main."""
        files = files or {"notes.txt": "mine\n"}
        self.at_approved(checks=checks, files=files)
        self.push_to_main({name: "theirs\n" for name in files})
        return self.git("rev-parse", BRANCH, cwd=self.origin)

    def test_no_checks_and_a_small_conflict_reaches_the_resolver(self):
        self.conflicting()
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 3, res.stderr)
        self.assertIn("SMALL-CONFLICT", res.stdout)
        self.assertEqual(self.job_state()["small_conflict"]["files"], ["notes.txt"])
        self.assert_no_merge_call()

    def test_no_checks_and_no_conflict_refuses(self):
        self.at_approved(checks=[])
        self.push_to_main({"other.txt": "theirs\n"})
        tip = self.git("rev-parse", BRANCH, cwd=self.origin)
        self.assert_refused("no checks yet, or one is still pending")
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), tip)

    def test_failed_check_and_a_conflict_refuses(self):
        tip = self.conflicting(checks=[{"status": "COMPLETED", "conclusion": "CANCELLED"}])
        self.assert_refused("has a failing check")
        self.assertNotIn("small_conflict", self.job_state())
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), tip)

    def test_no_checks_and_a_conflict_on_a_protected_path_refuses(self):
        self.conflicting(files={".github/x.yml": "mine\n"})
        self.assert_refused("protected_paths")
        self.assertNotIn("small_conflict", self.job_state())

    def assert_reaches_the_resolver(self, check):
        self.conflicting(checks=[check])
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 3, res.stderr)
        self.assertIn("SMALL-CONFLICT", res.stdout)
        self.assert_no_merge_call()

    def test_pending_check_run_and_a_conflict_reaches_the_resolver(self):
        self.assert_reaches_the_resolver(IN_PROGRESS)

    def test_pending_status_and_a_conflict_reaches_the_resolver(self):
        self.assert_reaches_the_resolver({"state": "PENDING"})

    def test_expected_status_and_a_conflict_reaches_the_resolver(self):
        self.assert_reaches_the_resolver({"state": "EXPECTED"})

    def test_failing_and_pending_checks_with_a_conflict_refuse(self):
        tip = self.conflicting(checks=[IN_PROGRESS, {"status": "COMPLETED", "conclusion": "FAILURE"}])
        self.assert_refused("has a failing check")
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), tip)

    def test_merge_tree_failure_refuses(self):
        self.at_approved(checks=[])
        self.patch_job('"merge-tree", "--write-tree", "HEAD"', '"merge-tree", "--bogus-flag", "HEAD"')
        self.assert_refused("git merge-tree failed")

    def test_no_checks_and_a_base_rewound_after_the_conflict_test_refuses(self):
        """Simulated: the sync is stubbed to push nothing, as if the base had been rewound."""
        self.conflicting()
        self.patch_job("pushed = sync_with_base(job)", "pushed = False")
        self.assert_refused("is clean but its checks are not green yet")

    def test_failing_gate_after_sync_goes_to_needs_human(self):
        wt = self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        self.set_checks(1)
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.git("rev-parse", BRANCH, cwd=self.origin)
        res = self.job("merge", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "needs-human")
        self.assertEqual(self.git("rev-parse", BRANCH, cwd=self.origin), tip)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assert_no_merge_call()

    # ---- a commit no gate or reviewer saw

    def tip(self):
        return self.git("rev-parse", BRANCH, cwd=self.origin)

    def push_late(self, wt):
        """Someone pushes a commit to the approved branch after the gate, and the worktree is fast-forwarded to it."""
        other = self.make_worktree("other", "test/other")
        self.git("reset", "-q", "--hard", f"origin/{BRANCH}", cwd=other)
        self.commit(other, {"late.txt": "late\n"})
        self.git("push", "-q", "origin", f"test/other:{BRANCH}", cwd=other)
        self.git("merge", "-q", "--ff-only", f"origin/{BRANCH}", cwd=wt)

    def assert_sent_to_owner(self, wt, *words):
        """job merge moves the job to needs-human for these words, and syncs, pushes and merges nothing."""
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        res = self.job("merge", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.job_state()["stage"], "needs-human", res.stderr)
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"), decision)
        for word in (*words, "The owner's feedback starts a round in which every reviewer runs"):
            self.assertIn(word, decision)
        self.assertNotIn(str(self.tmp), decision)
        self.assert_no_merge_call()
        self.assertEqual([c for c in self.gh_calls() if "statusCheckRollup" in c], [], "the PR's checks were read")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.tip(), tip)
        return decision

    def test_a_commit_pushed_after_the_gate_goes_to_the_owner(self):
        wt = self.at_approved()
        gated = self.tip()
        self.push_late(wt)
        self.assertNotEqual(self.tip(), gated)
        self.assert_sent_to_owner(wt, f"HEAD isn't the commit round 1's checks.md gated ({gated[:7]})")

    def test_an_ungated_commit_is_refused_before_the_checks_and_the_sync(self):
        wt = self.at_approved(checks=[{"status": "COMPLETED", "conclusion": "FAILURE"}])
        self.push_late(wt)
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_an_unreviewed_round_goes_to_the_owner(self):
        wt = self.at_approved()
        self.write_job(**{**self.job_state(), "unreviewed": 1})
        self.assert_sent_to_owner(wt, "Round 1 is marked unreviewed")

    def test_an_unreviewed_round_is_named_before_an_ungated_commit(self):
        wt = self.at_approved()
        self.write_job(**{**self.job_state(), "unreviewed": 1})
        self.push_late(wt)
        decision = self.assert_sent_to_owner(wt, "Round 1 is marked unreviewed")
        self.assertNotIn("HEAD isn't the commit", decision)

    def test_an_earlier_unreviewed_round_merges(self):
        self.at_approved()
        (self.job_dir(JOB) / "round-1").rename(self.job_dir(JOB) / "round-2")
        self.write_job(**{**self.job_state(), "round": 2, "unreviewed": 1})
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")

    def test_a_round_with_no_gated_commit_goes_to_the_owner(self):
        checks = {"no checks.md": None, "no COMMIT": "GATE: PASS\n",
                  "an unknown commit": f"GATE: PASS\nCOMMIT: {'0' * 40}\n"}
        wt = self.at_approved()
        approved, path = self.job_state(), self.job_dir(JOB) / "round-1" / "checks.md"
        for name, text in checks.items():
            with self.subTest(name):
                self.write_job(**approved)
                path.unlink(missing_ok=True)
                if text:
                    path.write_text(text)
                self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_a_merge_sync_base_gated_and_pushed_merges(self):
        wt = self.at_approved()
        before = self.tip()
        self.push_to_main({"other.txt": "theirs\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        head = self.git("rev-parse", "HEAD", cwd=wt)
        self.assertNotEqual(head, before)
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.merge_calls(), [["pr", "merge", "5", "--merge", "--match-head-commit", head]])
        self.assertEqual(self.job_state()["stage"], "merged")

    def failing_push(self):
        """Origin declines every push until the returned hook is deleted."""
        hook = self.origin / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho push declined >&2\nexit 1\n")
        hook.chmod(0o755)
        return hook

    def pending_after_push(self):
        """As on GitHub, a push makes a new PR head, whose checks are pending until CI finishes."""
        hook, path = self.origin / "hooks" / "post-receive", self.gh_dir / "fixtures.json"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/usr/bin/env python3\nimport json\n"
                        f"p = {str(path)!r}\nfx = json.load(open(p))\n"
                        f"fx['prs']['5']['statusCheckRollup'] = [{IN_PROGRESS!r}]\njson.dump(fx, open(p, 'w'))\n")
        hook.chmod(0o755)

    def test_a_merge_after_a_failed_push_syncs_again(self):
        wt = self.at_approved()
        head = self.tip()
        self.push_to_main({"other.txt": "theirs\n"})
        hook = self.failing_push()
        self.assert_refused("push declined")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertNotIn(head, (self.job_dir(JOB) / "round-1" / "checks.md").read_text())  # it names the undone merge
        hook.unlink()
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        merged = self.merge_calls()[0][-1]
        parents = self.git("rev-list", "--parents", "-n", "1", merged).split()[1:]
        self.assertEqual(parents, [head, self.git("rev-parse", "origin/main")])
        self.assertEqual(self.job_state()["stage"], "merged")

    def test_a_retry_that_stops_at_pending_checks_merges_once_they_are_green(self):
        self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        hook = self.failing_push()
        self.assert_refused("push declined")
        hook.unlink()
        self.pending_after_push()
        before = self.tip()
        res = self.job("merge", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("run `job merge` again when its checks are green", res.stderr)
        self.assertNotEqual(self.tip(), before)
        self.assert_no_merge_call()
        self.set_pr(5, checks=[GREEN])
        res = self.job("merge", JOB)
        self.assertEqual(self.job_state()["stage"], "merged", res.stderr)

    def test_a_job_sync_base_retried_after_a_failed_push_merges(self):
        self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        hook = self.failing_push()
        self.assertIn("push declined", self.job("sync-base", JOB).stderr)
        hook.unlink()
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        res = self.job("merge", JOB)
        self.assertEqual(self.job_state()["stage"], "merged", res.stderr)

    def test_a_failed_push_keeps_the_mark_of_a_commit_no_reviewer_saw(self):
        wt = self.at_approved()
        self.push_late(wt)
        self.push_to_main({"other.txt": "theirs\n"})
        hook = self.failing_push()
        self.assertIn("push declined", self.job("sync-base", JOB).stderr)
        hook.unlink()
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["unreviewed"], 1)
        self.assert_sent_to_owner(wt, "Round 1 is marked unreviewed")

    def at_small_conflict(self):
        """An approved job whose sync stopped at a small conflict for the resolver."""
        wt = self.at_approved()
        self.push_to_main({"notes.txt": "theirs\n"})
        res = self.job("sync-base", JOB)
        self.assertEqual(res.returncode, 3, res.stderr)
        self.assertNotIn("merge", self.job_state()["small_conflict"])
        return wt

    def resolve(self, wt):
        """What the resolver agent does: merge the base, fix the file, commit the merge."""
        self.assertNotEqual(self.run_cmd(["git", "merge", "--no-edit", "origin/main"], cwd=wt).returncode, 0)
        self.commit(wt, {"notes.txt": "mine\ntheirs\n"}, "merge")

    def test_a_resolver_merge_waiting_for_resolve_check_stays_approved(self):
        wt = self.at_small_conflict()
        self.resolve(wt)
        for unreviewed in ({}, {"unreviewed": 1}):
            with self.subTest(unreviewed):
                self.write_job(**{**self.job_state(), **unreviewed})
                self.assert_refused("isn't the local HEAD")

    def test_a_leftover_small_conflict_lets_no_ungated_commit_through(self):
        with self.subTest("an unpushed ordinary commit"):
            wt = self.at_small_conflict()
            approved = self.job_state()
            self.commit(wt, {"late.txt": "late\n"})
            self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")
        with self.subTest("a pushed ordinary commit"):
            self.write_job(**approved)
            self.git("push", "-q", "origin", f"HEAD:{BRANCH}", cwd=wt)
            self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_a_merge_of_the_base_onto_another_commit_goes_to_the_owner(self):
        wt = self.at_small_conflict()
        self.commit(wt, {"late.txt": "late\n"})
        self.resolve(wt)
        self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_an_ungated_merge_resolve_check_already_took_goes_to_the_owner(self):
        wt = self.at_small_conflict()
        self.resolve(wt)
        state = self.job_state()
        state["small_conflict"]["merge"] = self.git("rev-parse", "HEAD", cwd=wt)
        self.write_job(**state)
        self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_the_printed_fast_forward_says_where_the_job_goes_next(self):
        wt = self.at_approved()
        other = self.make_worktree("other", "test/other")
        self.git("reset", "-q", "--hard", f"origin/{BRANCH}", cwd=other)
        self.commit(other, {"late.txt": "late\n"})
        self.git("push", "-q", "origin", f"test/other:{BRANCH}", cwd=other)
        res = self.job("merge", JOB)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertIn("`job merge` then sends an approved job to needs-human", res.stderr)
        (self.gh_dir / "calls.jsonl").unlink()  # the first call got as far as the PR's checks
        command = res.stderr.split("run `")[1].split("`")[0]
        self.assertEqual(self.run_cmd(["sh", "-c", command]).returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), self.tip())
        self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_the_refusal_when_both_sides_have_commits_says_where_the_job_goes_next(self):
        wt = self.at_approved()
        other = self.make_worktree("other", "test/other")
        self.git("reset", "-q", "--hard", f"origin/{BRANCH}", cwd=other)
        self.commit(other, {"late.txt": "late\n"})
        self.git("push", "-q", "origin", f"test/other:{BRANCH}", cwd=other)
        self.commit(wt, {"local.txt": "local\n"})
        res = self.job("sync-base", JOB)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("the worktree has commits that aren't on origin", res.stderr)
        self.assertIn("`job merge` then sends an approved job to needs-human if the round's gate never checked those "
                      "commits", res.stderr)
        (self.gh_dir / "calls.jsonl").unlink(missing_ok=True)
        command = res.stderr.split("run `")[1].split("`")[0]
        self.assertEqual(self.run_cmd(["sh", "-c", command]).returncode, 0)
        self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")

    def test_a_pushed_merge_shaped_like_the_resolvers_goes_to_the_owner(self):
        wt = self.at_small_conflict()
        self.resolve(wt)
        self.git("push", "-q", "origin", f"HEAD:{BRANCH}", cwd=wt)
        sc = self.job_state()["small_conflict"]
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=wt).split()[1:], [sc["head"], sc["base"]])
        self.assert_sent_to_owner(wt, "HEAD isn't the commit round 1's checks.md gated")


if __name__ == "__main__":
    unittest.main()
