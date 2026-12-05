import re
import sys
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"
BRANCH = "feat/issue-1-add-dark-mode-to"
ROUTED = {"reviewers": {"code": "sonnet", "adversarial": "sonnet"}}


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
        self.assertIn("DECISION: REJECT", res.stderr)
        self.assertEqual(self.job_bytes(), before)


class NoMergeTest(Env):
    def test_no_script_calls_pr_merge(self):
        pattern = re.compile(r"""pr["',\s]+merge""")
        for script in (SOURCE / "factory" / "bin").iterdir():
            for n, line in enumerate(script.read_text().splitlines(), 1):
                self.assertIsNone(pattern.search(line), f"{script.name}:{n} calls pr merge")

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

    def test_queue_marks_a_merged_pr_merged(self):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(stage="approved", pr=5, branch=BRANCH)
        self.set_pr(5, "MERGED")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["stage"], "merged")
        self.assert_no_merge_call()


def second_create_is_refused(env):
    env.add_issue(1, "Add dark mode to the app")
    env.add_issue(2, "Fix the login page")
    env.write_job(stage="build")
    res = env.job("create", "2")
    env.assertNotEqual(res.returncode, 0, "a second job was created")
    env.assertIn("concurrency 1 reached", res.stderr)
    env.assertFalse(any(p.name.startswith("002") for p in (env.repo / "factory" / "jobs").iterdir()))


def third_job_is_held_at_2(env):
    for n, title in ((1, "Add dark mode to the app"), (2, "Fix the login page"), (3, "Rename the config")):
        env.add_issue(n, title)
    env.set_config(concurrency=2)
    env.write_job(stage="build", round=1)
    res = env.job("create", "2")
    env.assertEqual(res.returncode, 0, res.stderr)
    res = env.job("create", "3")
    env.assertNotEqual(res.returncode, 0, "a third job was created")
    env.assertIn("concurrency 2 reached", res.stderr)
    res = env.job("queue")
    env.assertEqual(res.returncode, 0, res.stderr)
    rows = {line.split("\t")[1]: line.split("\t") for line in res.stdout.splitlines()}
    env.assertEqual(rows["3"][0], "hold")


INVALID = (0, -1, 4, 1.5, "2", True)


def invalid_values_are_refused(env):
    env.add_issue(2, "Fix the login page")
    for value in INVALID:
        env.set_config(concurrency=value)
        for args in (("create", "2"), ("queue",)):
            res = env.job(*args)
            env.assertNotEqual(res.returncode, 0, f"{args[0]} accepted concurrency {value!r}")
            env.assertIn("positive integer", res.stderr)
            env.assertIn("1, 2 or 3", res.stderr)


class ConcurrencyTest(Env):
    def test_second_create_is_refused(self):
        second_create_is_refused(self)

    def test_queue_shows_hold(self):
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build", round=1)
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        rows = {line.split("\t")[1]: line.split("\t") for line in res.stdout.splitlines()}
        self.assertEqual(rows["1"][0], "resume")
        self.assertEqual(rows["2"][0], "hold")

    def test_parked_job_frees_the_slot(self):
        self.add_issue(2, "Fix the login page")
        for stage in ("needs-info", "needs-human"):
            with self.subTest(stage=stage):
                self.write_job(stage=stage)
                res = self.job("create", "2")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.job_dir(res.stdout.strip()).joinpath("job.json").unlink()

    def test_approved_job_keeps_the_slot(self):
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="approved", pr=5)
        res = self.job("create", "2")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("concurrency 1 reached", res.stderr)

    def test_two_jobs_run_and_a_third_is_held_at_2(self):
        third_job_is_held_at_2(self)

    def test_invalid_values_are_refused(self):
        invalid_values_are_refused(self)

    def test_preflight_checks_the_value(self):
        for value in (1, 2, 3, *INVALID):
            self.set_config(concurrency=value)
            res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
            line = next(l for l in res.stdout.splitlines() if "concurrency" in l)
            self.assertEqual(line.startswith("ok"), value in (1, 2, 3) and value is not True, f"{value!r}: {line}")

    def test_guard_tests_fail_without_require_slot_check(self):
        self.patch_job("require(len(busy) < CONCURRENCY,", "require(True,")
        with self.assertRaises(AssertionError):
            third_job_is_held_at_2(self)

    def test_guard_tests_fail_without_validation(self):
        self.patch_job("require(isinstance(CONCURRENCY, int) and not isinstance(CONCURRENCY, bool) "
                       "and 1 <= CONCURRENCY <= 3,", "require(True,")
        with self.assertRaises(AssertionError):
            invalid_values_are_refused(self)


JOB_A, JOB_B = "001-add-dark-mode", "002-fix-the-login"
BRANCH_A, BRANCH_B = "feat/issue-1-a", "feat/issue-2-b"


class StaleTest(Env):
    def setUp(self):
        super().setUp()
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.set_pr(5, "OPEN")
        self.set_pr(6, "OPEN")

    def make_job(self, job_id, issue, pr, branch, files, stage="approved"):
        wt = self.make_worktree(job_id, branch)
        self.commit(wt, files)
        self.git("push", "-q", "origin", branch, cwd=wt)
        self.write_job(job_id, issue=issue, pr=pr, branch=branch, stage=stage, round=2, round_limit=3,
                       worktree=str(wt))
        return wt

    def origin_ref(self, ref):
        return self.git("ls-remote", "origin", ref).split()[0]

    def merge_a(self, wt):
        """The owner merges A: its commit lands on origin's main."""
        self.git("push", "-q", "origin", f"{BRANCH_A}:main", cwd=wt)

    def both_approved(self):
        wt_a = self.make_job(JOB_A, 1, 5, BRANCH_A, {"a.txt": "a\n"})
        wt_b = self.make_job(JOB_B, 2, 6, BRANCH_B, {"b.txt": "b\n"})
        self.set_pr(5, "MERGED")
        self.merge_a(wt_a)
        return wt_a, wt_b

    def test_merge_makes_the_other_job_stale(self):
        self.set_config(concurrency=2)
        _, wt_b = self.both_approved()
        main_before = self.origin_ref("refs/heads/main")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(JOB_A)["stage"], "merged")
        b = self.job_state(JOB_B)
        self.assertEqual((b["stage"], b["round"], b["round_limit"], b["ended"]), ("gate", 3, 4, None))
        self.assertTrue((self.job_dir(JOB_B) / "round-3").is_dir())
        self.git("merge-base", "--is-ancestor", "origin/main", "HEAD", cwd=wt_b)
        self.assertEqual(self.origin_ref("refs/heads/main"), main_before)
        self.assertEqual(self.origin_ref(f"refs/heads/{BRANCH_B}"), self.git("rev-parse", "HEAD", cwd=wt_b))
        calls = self.gh_calls()
        self.assertIn(["issue", "edit", "2", "--remove-label", "factory:approved"], calls)
        self.assertTrue(any(c[:3] == ["pr", "comment", "6"] for c in calls))
        self.assert_no_merge_call()

    def test_dirty_stale_job_does_not_block_the_queue(self):
        self.set_config(concurrency=2)
        _, wt_b = self.both_approved()
        (wt_b / "b.txt").write_text("dirty\n")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(JOB_B)["stage"], "approved")
        self.assertIn("uncommitted", res.stderr)

    def test_at_concurrency_1_nothing_changes(self):
        _, wt_b = self.both_approved()
        head = self.git("rev-parse", "HEAD", cwd=wt_b)
        remote = self.origin_ref(f"refs/heads/{BRANCH_B}")
        before = self.job_bytes(JOB_B)
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_bytes(JOB_B), before)
        self.assertEqual(self.job_state(JOB_B)["stage"], "approved")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt_b), head)
        self.assertEqual(self.origin_ref(f"refs/heads/{BRANCH_B}"), remote)

    def approve(self):
        (self.job_dir(JOB_B) / "decision.md").write_text("APPROVE\n\n## Why\nFine.\n")
        self.write_job(JOB_B, issue=2, pr=6, branch=BRANCH_B, stage="approve", round=2, round_limit=3,
                       worktree=str(self.repo / ".worktrees" / JOB_B))
        return self.job("advance", JOB_B, "approved")

    def test_approve_trigger_sends_a_stale_job_to_gate(self):
        self.set_config(concurrency=2)
        self.both_approved()
        res = self.approve()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(JOB_B)["stage"], "gate")

    def test_approve_trigger_approves_a_fresh_job(self):
        self.set_config(concurrency=2)
        self.make_job(JOB_B, 2, 6, BRANCH_B, {"b.txt": "b\n"}, stage="approve")
        res = self.approve()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(JOB_B)["stage"], "approved")

    def test_approve_at_concurrency_1_ignores_staleness(self):
        self.both_approved()
        res = self.approve()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state(JOB_B)["stage"], "approved")

    def test_explicit_gate_needs_a_stale_job_at_concurrency_above_1(self):
        self.make_job(JOB_B, 2, 6, BRANCH_B, {"b.txt": "b\n"})
        for value in (1, 2):
            self.set_config(concurrency=value)
            res = self.job("advance", JOB_B, "gate")
            self.assertNotEqual(res.returncode, 0)
            self.assertEqual(self.job_state(JOB_B)["stage"], "approved")

    def test_conflict_goes_to_needs_human(self):
        self.set_config(concurrency=2)
        wt_a = self.make_job(JOB_A, 1, 5, BRANCH_A, {"shared.txt": "from a\n"})
        wt_b = self.make_job(JOB_B, 2, 6, BRANCH_B, {"shared.txt": "from b\n"})
        self.set_pr(5, "MERGED")
        self.merge_a(wt_a)
        head = self.git("rev-parse", "HEAD", cwd=wt_b)
        remote = self.origin_ref(f"refs/heads/{BRANCH_B}")
        res = self.job("queue")
        self.assertEqual(res.returncode, 0, res.stderr)
        b = self.job_state(JOB_B)
        self.assertEqual((b["stage"], b["round"]), ("needs-human", 2))
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt_b), head)
        self.assertEqual(self.origin_ref(f"refs/heads/{BRANCH_B}"), remote)
        self.assertEqual(self.git("status", "--porcelain", cwd=wt_b), "")
        self.assertFalse((Path(self.git("rev-parse", "--git-dir", cwd=wt_b)) / "rebase-merge").exists())
        self.assertTrue((self.job_dir(JOB_B) / "decision.md").read_text().startswith("ESCALATE"))
        self.assertIn(["issue", "edit", "2", "--add-label", "factory:needs-human", "--remove-label", "factory:approved"], self.gh_calls())

    def test_guard_tests_fail_without_the_concurrency_condition(self):
        self.patch_job("    if CONCURRENCY > 1:\n        for j in jobs.values():",
                       "    if True:\n        for j in jobs.values():")
        with self.assertRaises(AssertionError):
            self.test_at_concurrency_1_nothing_changes()

    def test_job_only_force_pushes_with_a_lease(self):
        text = (SOURCE / "factory" / "bin" / "job").read_text()
        for line in text.splitlines():
            if "force" in line:
                self.assertTrue("--force-with-lease" in line or "worktree" in line, line)


class BranchNameTest(Env):
    def accepted_job(self, **intake):
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(agents=ROUTED)
        self.write_intake(**intake)

    def test_invalid_type_is_refused(self):
        self.accepted_job(type="wip")
        before = self.job_bytes()
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("TYPE: wip", res.stderr)
        self.assertEqual(self.job_bytes(), before)

    def test_slug_is_first_four_lowercase_words(self):
        self.add_issue(1, "Fix: the  Login-Page, again!")
        self.write_job(title="Fix: the  Login-Page, again!", agents=ROUTED)
        self.write_intake(type="fix")
        res = self.job("advance", JOB, "spec")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.job_state()["branch"], "fix/issue-1-fix-the-login-page")

    def test_leftover_local_branch_is_refused(self):
        self.accepted_job()
        self.git("branch", BRANCH)
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already exists", res.stderr)
        self.assertEqual(self.job_state()["stage"], "intake")

    def test_leftover_origin_branch_is_refused(self):
        self.accepted_job()
        self.git("push", "-q", "origin", f"main:refs/heads/{BRANCH}")
        res = self.job("advance", JOB, "spec")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already exists", res.stderr)
        self.assertEqual(self.job_state()["stage"], "intake")


if __name__ == "__main__":
    unittest.main()
