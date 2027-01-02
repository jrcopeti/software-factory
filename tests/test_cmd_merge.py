import json
import unittest

from tests.harness import Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
GREEN = {"status": "COMPLETED", "conclusion": "SUCCESS"}
IN_PROGRESS = {"status": "IN_PROGRESS", "conclusion": ""}
FAILED = {"status": "COMPLETED", "conclusion": "FAILURE"}
NOT_GATED = "HEAD isn't the commit round 1's checks.md gated"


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
        (self.job_dir(JOB) / "decision-1.md").write_text("APPROVE\n\n## Why\nIt works.\n")
        self.set_pr(5, checks=checks)
        return wt

    def set_pr(self, number, **fields):
        super().set_pr(number, headRefName=BRANCH, **fields)

    def write_checks(self, commit):
        """The round's checks.md, as a gate that passed on commit leaves it."""
        (self.job_dir(JOB) / "round-1" / "checks.md").write_text(f"GATE: PASS\nCOMMIT: {commit}\n")

    def push_to_main(self, files):
        wt = self.make_worktree("seed", "test/seed")
        self.commit(wt, files)
        self.git("push", "-q", "origin", "test/seed:main", cwd=wt)
        self.git("worktree", "remove", "--force", wt)
        self.git("branch", "-q", "-D", "test/seed")
        self.git("fetch", "-q", "origin")

    def assert_refused(self, *words, arg=JOB):
        before = self.job_bytes()
        res = self.job("merge", arg)
        self.assertEqual(res.returncode, 1, res.stderr)
        for word in words:
            self.assertIn(word, res.stderr)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertEqual(self.job_bytes(), before)
        self.assert_no_merge_call()

    def merge_calls(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "merge"]]

    def update_calls(self):
        return [c for c in self.gh_calls() if c[:2] == ["pr", "update-branch"]]

    def comments(self):
        return [c[c.index("--body") + 1].split("\n", 1)[1] for c in self.gh_calls() if c[:3] == ["pr", "comment", "5"]]

    def assert_merges(self, head):
        """job merge merges the PR, pinned to head."""
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.merge_calls(), [["pr", "merge", "5", "--merge", "--match-head-commit", head]])
        self.assertEqual(self.job_state()["stage"], "merged")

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

    def test_a_null_list_of_checks_refuses(self):
        self.at_approved()
        self.set_pr(5, statusCheckRollup=None)
        self.assert_refused("no checks yet, or one is still pending")

    def test_an_escalated_path_is_named_before_a_failing_check(self):
        self.at_approved(files={".claude/agents/x.md": "x\n"}, checks=[FAILED])
        self.assert_refused(".claude/agents/x.md")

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

    # ---- a branch behind the base

    def github_merges_main(self):
        """What GitHub does for `gh pr update-branch`: a merge of main on the PR's branch, made outside the worktree."""
        other = self.repo / ".worktrees" / "github"
        if not other.exists():
            self.make_worktree("github", "test/github")
        self.git("fetch", "-q", "origin", cwd=other)
        self.git("reset", "-q", "--hard", f"origin/{BRANCH}", cwd=other)
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=other)
        self.git("push", "-q", "origin", f"test/github:{BRANCH}", cwd=other)
        return self.tip()

    def test_a_branch_behind_the_base_is_updated_on_github(self):
        wt = self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        path = self.job_dir(JOB) / "round-1" / "checks.md"
        before = self.tip(), path.read_bytes()
        for name, checks in {"green": [GREEN], "pending": [IN_PROGRESS], "no checks": []}.items():
            with self.subTest(name):
                self.set_pr(5, checks=checks)
                (self.gh_dir / "calls.jsonl").unlink(missing_ok=True)
                self.assert_refused("GitHub updated its branch", "run `job merge` again when its checks are green")
                self.assertEqual(self.update_calls(), [["pr", "update-branch", "5"]])
                self.assertEqual((self.tip(), path.read_bytes()), before)
                self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), before[0])

    def test_an_updated_branch_merges_once_its_checks_are_green(self):
        wt = self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_refused("GitHub updated its branch")
        merge = self.github_merges_main()
        self.set_pr(5, checks=[IN_PROGRESS])
        self.assert_refused("no checks yet, or one is still pending")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), merge)
        self.set_pr(5, checks=[GREEN])
        self.assert_merges(merge)
        self.assertEqual(len(self.update_calls()), 1)

    def test_checks_of_the_head_before_an_update_do_not_count(self):
        """GitHub's branch has the update, and the PR still reports the head before it."""
        self.at_approved()
        old = self.tip()
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_refused("GitHub updated its branch")
        merge = self.github_merges_main()
        for check in (GREEN, FAILED):
            with self.subTest(check["conclusion"]):
                self.set_pr(5, checks=[check], headRefOid=old)
                self.assert_refused("no checks yet, or one is still pending")
        self.set_pr(5, checks=[GREEN])
        self.assert_merges(merge)

    def test_an_update_that_moves_the_change_to_an_escalated_path_is_refused(self):
        """The branch edits tool.py and the base renames it, so GitHub's clean merge changes the new path."""
        self.set_config(escalate_paths=["factory/bin/*"])
        text = "".join(f"line {i}\n" for i in range(20))
        self.push_to_main({"tool.py": text})
        self.at_approved(files={"tool.py": text.replace("line 3\n", "line three\n")})
        self.push_to_main({"tool.py": None, "factory/bin/tool.py": text})
        self.assert_refused("GitHub updated its branch")
        merge = self.github_merges_main()
        self.assertIn("line three", self.git("show", f"{merge}:factory/bin/tool.py"))
        self.assert_refused("escalate_paths match factory/bin/tool.py")

    def test_two_updates_merge(self):
        self.at_approved()
        for name in ("other.txt", "another.txt"):
            self.push_to_main({name: "theirs\n"})
            merge = self.github_merges_main()
        self.assert_merges(merge)
        self.assertEqual(self.update_calls(), [])

    def test_a_failed_update_leaves_the_job_approved(self):
        self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        self.fixtures["fail"] = [["pr", "update-branch"]]
        self.save_fixtures()
        self.assert_refused("Bad credentials")

    def test_a_branch_with_a_local_commit_is_not_updated(self):
        wt = self.at_approved()
        self.commit(wt, {"local.txt": "local\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_refused("isn't pushed")
        self.assertEqual(self.update_calls(), [])

    def test_a_merge_of_the_base_that_is_not_on_origin_is_refused(self):
        wt = self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        self.git("merge", "-q", "--no-edit", "origin/main", cwd=wt)
        self.assert_refused("isn't pushed")

    def test_a_failed_conflict_test_refuses(self):
        self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        self.patch_job('"--write-tree", ours, theirs', '"--bogus-flag", ours, theirs')
        self.assert_refused("git merge-tree failed")
        self.assertEqual(self.update_calls(), [])

    # ---- a branch that conflicts with the base

    def conflicting(self, checks=(GREEN,), files=None):
        """An approved PR whose files conflict with a new commit on main. Returns its worktree."""
        files = files or {"notes.txt": "mine\n"}
        wt = self.at_approved(checks=checks, files=files)
        self.push_to_main({name: "theirs\n" for name in files})
        return wt

    def assert_starts_a_round(self, checks):
        wt = self.conflicting(checks)
        tip = self.tip()
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn("conflicts with origin/main, so round 2 started", res.stderr)
        self.assertIn("nothing was merged", res.stderr)
        state, head = self.job_state(), self.git("rev-parse", "HEAD", cwd=wt)
        self.assertEqual((state["stage"], state["round"], state["round_head"]), ("build", 2, head))
        self.assertEqual(self.git("rev-list", "--parents", "-n", "1", "HEAD", cwd=wt).split()[1:],
                         [tip, self.git("rev-parse", "main", cwd=self.origin)])
        self.assertIn("<<<<<<< HEAD\n", (wt / "notes.txt").read_text())
        self.assertEqual(self.tip(), tip)
        [comment] = self.comments()
        self.assertTrue(comment.startswith("### Factory: conflict round\n"), comment)
        self.assertIn(["issue", "edit", "1", "--remove-label", "factory:approved"], self.gh_calls())
        self.assertEqual(self.update_calls(), [])
        self.assert_no_merge_call()

    def test_a_conflict_with_green_checks_starts_a_round(self):
        self.assert_starts_a_round([GREEN])

    def test_a_conflict_with_no_checks_starts_a_round(self):
        self.assert_starts_a_round([])

    def test_a_conflict_with_a_pending_check_run_starts_a_round(self):
        self.assert_starts_a_round([IN_PROGRESS])

    def test_a_conflict_with_a_pending_status_starts_a_round(self):
        self.assert_starts_a_round([{"state": "PENDING"}])

    def test_a_conflict_with_an_expected_status_starts_a_round(self):
        self.assert_starts_a_round([{"state": "EXPECTED"}])

    def test_a_kept_conflict_merge_gets_its_round_when_the_base_moves_on(self):
        """A try that failed partway keeps the conflict merge, and the newer base commit doesn't conflict."""
        wt = self.conflicting()
        tip = self.tip()
        self.fixtures["fail_once"] = [["issue", "edit"]]
        self.save_fixtures()
        self.assert_refused("Bad Gateway")
        self.push_to_main({"other.txt": "theirs\n"})
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertEqual((self.job_state()["stage"], self.job_state()["round"]), ("build", 2), res.stderr)
        self.assertEqual([c.split("\n")[0] for c in self.comments()], ["### Factory: conflict round"])
        self.assertIn("<<<<<<< HEAD\n", (wt / "notes.txt").read_text())
        self.assertTrue((wt / "other.txt").exists())
        self.assertEqual(self.tip(), tip)
        self.assertEqual(self.update_calls(), [])
        self.assert_no_merge_call()

    def test_a_conflict_git_cannot_mark_goes_to_the_owner(self):
        self.push_to_main({"old.txt": "one\n"})
        wt = self.at_approved(files={"old.txt": "two\n"})
        self.push_to_main({"old.txt": None})
        head = self.tip()
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual((self.job_state()["stage"], self.job_state()["round"]), ("needs-human", 1))
        [comment] = self.comments()
        self.assertTrue(comment.startswith("### Factory: conflict for the owner\n"), comment)
        self.assertIn("old.txt", comment)
        self.assertEqual((self.git("rev-parse", "HEAD", cwd=wt), self.tip()), (head, head))
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.update_calls(), [])
        self.assert_no_merge_call()

    def assert_refused_before_any_update(self, *words):
        tip = self.tip()
        self.assert_refused(*words)
        self.assertEqual((self.update_calls(), self.comments(), self.tip()), ([], [], tip))

    def test_a_failing_check_refuses_before_an_update(self):
        self.at_approved(checks=[IN_PROGRESS, FAILED])
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_refused_before_any_update("has a failing check")

    def test_a_failing_check_refuses_before_a_conflict_round(self):
        self.conflicting()
        for check in (FAILED, {"status": "COMPLETED", "conclusion": "CANCELLED"}):
            with self.subTest(check["conclusion"]):
                self.set_pr(5, checks=[IN_PROGRESS, check])
                self.assert_refused_before_any_update("has a failing check")

    def test_a_protected_path_refuses_before_an_update(self):
        self.at_approved(files={".github/x.yml": "mine\n"})
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_refused_before_any_update(".github/x.yml")

    def test_an_escalated_path_refuses_before_a_conflict_round(self):
        self.conflicting(files={".claude/agents/x.md": "mine\n"})
        self.assert_refused_before_any_update(".claude/agents/x.md")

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
        """job merge moves the job to needs-human for these words, and updates, pushes and merges nothing."""
        head, tip = self.git("rev-parse", "HEAD", cwd=wt), self.tip()
        res = self.job("merge", JOB)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.job_state()["stage"], "needs-human", res.stderr)
        decision = (self.job_dir(JOB) / "decision-1.md").read_text()
        self.assertTrue(decision.startswith("ESCALATE"), decision)
        for word in (*words, "The owner's feedback starts a round in which every reviewer runs"):
            self.assertIn(word, decision)
        self.assertNotIn(str(self.tmp), decision)
        self.assert_no_merge_call()
        self.assertEqual(self.update_calls(), [])
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), head)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")
        self.assertEqual(self.tip(), tip)
        return decision

    def test_a_commit_pushed_after_the_gate_goes_to_the_owner(self):
        wt = self.at_approved()
        gated = self.tip()
        self.push_late(wt)
        self.assertNotEqual(self.tip(), gated)
        self.assert_sent_to_owner(wt, f"{NOT_GATED} ({gated[:7]})")

    def test_an_unseen_commit_goes_to_the_owner_before_pending_checks_are_read(self):
        wt = self.at_approved(checks=[IN_PROGRESS])
        self.push_late(wt)
        self.assert_sent_to_owner(wt, NOT_GATED)

    def test_an_unseen_commit_under_an_update_goes_to_the_owner(self):
        wt = self.at_approved()
        self.push_late(wt)
        self.push_to_main({"other.txt": "theirs\n"})
        self.assert_refused("GitHub updated its branch")
        (self.gh_dir / "calls.jsonl").unlink()
        self.github_merges_main()
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("merge", "-q", "--ff-only", f"origin/{BRANCH}", cwd=wt)
        self.assert_sent_to_owner(wt, NOT_GATED)

    def test_a_base_merge_edited_by_hand_goes_to_the_owner(self):
        wt = self.at_approved()
        gated = self.tip()
        self.push_to_main({"other.txt": "theirs\n"})
        self.git("merge", "-q", "--no-commit", "--no-ff", "origin/main", cwd=wt)
        self.commit(wt, {"extra.txt": "nobody saw this\n"}, "merge")
        self.git("push", "-q", "origin", f"HEAD:{BRANCH}", cwd=wt)
        self.assertEqual(self.git("rev-list", "--count", "--merges", f"{gated}..HEAD", cwd=wt), "1")
        self.assert_sent_to_owner(wt, f"{NOT_GATED} ({gated[:7]})")

    def test_a_gated_merge_that_was_undone_goes_to_the_owner(self):
        wt = self.at_approved()
        self.push_to_main({"other.txt": "theirs\n"})
        hook = self.failing_push()
        self.assertIn("push declined", self.job("sync-base", JOB).stderr)  # checks.md names the merge it then undid
        hook.unlink()
        self.github_merges_main()
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("merge", "-q", "--ff-only", f"origin/{BRANCH}", cwd=wt)
        gated = (self.job_dir(JOB) / "round-1" / "checks.md").read_text().split("COMMIT: ")[1][:7]
        self.assert_sent_to_owner(wt, f"{NOT_GATED} ({gated})")

    def test_checks_that_pass_no_known_commit_go_to_the_owner(self):
        wt = self.at_approved()
        head = self.tip()
        checks = {"no checks.md": (None, "none"), "no COMMIT": ("GATE: PASS\n", "none"),
                  "no GATE": (f"COMMIT: {head}\n", head[:7]), "a failed gate": (f"GATE: FAIL\nCOMMIT: {head}\n", head[:7]),
                  "an unknown commit": (f"GATE: PASS\nCOMMIT: {'0' * 40}\n", "0000000"),
                  "a ref name": ("GATE: PASS\nCOMMIT: HEAD\n", "none"),
                  "a short sha": (f"GATE: PASS\nCOMMIT: {head[:12]}\n", "none"),
                  "an option": ("GATE: PASS\nCOMMIT: --all\n", "none")}
        approved, path = self.job_state(), self.job_dir(JOB) / "round-1" / "checks.md"
        for name, (text, sha) in checks.items():
            with self.subTest(name):
                self.write_job(**approved)
                path.unlink(missing_ok=True)
                if text:
                    path.write_text(text)
                self.assert_sent_to_owner(wt, f"{NOT_GATED} ({sha})")

    def test_an_old_unreviewed_key_changes_nothing(self):
        self.at_approved()
        self.write_job(**{**self.job_state(), "unreviewed": 1})
        self.assert_merges(self.tip())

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

    def test_a_resolvers_merge_nobody_checked_goes_to_the_owner(self):
        wt = self.conflicting()
        self.assertEqual(self.job("sync-base", JOB).returncode, 3)
        self.assertNotIn("merge", self.job_state()["small_conflict"])
        self.assertNotEqual(self.run_cmd(["git", "merge", "--no-edit", "origin/main"], cwd=wt).returncode, 0)
        self.commit(wt, {"notes.txt": "mine\ntheirs\n"}, "merge")
        self.assert_sent_to_owner(wt, NOT_GATED)

    def test_the_printed_fast_forward_says_where_the_job_goes_next(self):
        wt = self.at_approved()
        other = self.make_worktree("other", "test/other")
        self.git("reset", "-q", "--hard", f"origin/{BRANCH}", cwd=other)
        self.commit(other, {"late.txt": "late\n"})
        self.git("push", "-q", "origin", f"test/other:{BRANCH}", cwd=other)
        res = self.job("merge", JOB)
        self.assertEqual(self.job_state()["stage"], "approved")
        self.assertIn("`job merge` then sends an approved job to needs-human", res.stderr)
        command = res.stderr.split("run `")[1].split("`")[0]
        self.assertEqual(self.run_cmd(["sh", "-c", command]).returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), self.tip())
        self.assert_sent_to_owner(wt, NOT_GATED)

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
        command = res.stderr.split("run `")[1].split("`")[0]
        self.assertEqual(self.run_cmd(["sh", "-c", command]).returncode, 0)
        self.assert_sent_to_owner(wt, NOT_GATED)


if __name__ == "__main__":
    unittest.main()
