import re
import unittest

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


def concurrency_2_is_refused(env):
    env.add_issue(2, "Fix the login page")
    env.set_config(concurrency=2)
    res = env.job("create", "2")
    env.assertNotEqual(res.returncode, 0, "concurrency 2 was accepted")
    env.assertIn("concurrency must be 1", res.stderr)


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

    def test_concurrency_2_is_refused(self):
        concurrency_2_is_refused(self)

    def test_guard_tests_fail_without_require_slot_check(self):
        self.patch_job("require(len(busy) < CONCURRENCY,", "require(True,")
        with self.assertRaises(AssertionError):
            second_create_is_refused(self)

    def test_guard_tests_fail_without_one_job_check(self):
        self.patch_job('    require(CONCURRENCY == 1, "concurrency must be 1 in factory/config.json (ADR 5)")',
                       "    pass")
        with self.assertRaises(AssertionError):
            concurrency_2_is_refused(self)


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
