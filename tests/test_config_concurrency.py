"""The `concurrency` config key: the slot limit and its validation."""

import sys
import unittest

from tests.harness import Env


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


INVALID = (0, -1, 1.5, "2", True)


def invalid_values_are_refused(env):
    env.add_issue(2, "Fix the login page")
    for value in INVALID:
        env.set_config(concurrency=value)
        for args in (("create", "2"), ("queue",)):
            res = env.job(*args)
            env.assertNotEqual(res.returncode, 0, f"{args[0]} accepted concurrency {value!r}")
            env.assertIn("positive whole number (1 or more)", res.stderr)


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

    def test_queue_resumes_an_approved_job_with_a_small_conflict(self):
        self.add_issue(1, "Add dark mode to the app")
        self.set_pr(5)
        small = {"base": "abc", "head": "def", "files": ["a.txt"], "lines": 2, "small_lines": 20}
        accepted = {**small, "merge": "fff"}
        for conflict, row in ((small, ["resume", "1", "001-add-dark-mode", "approved",
                                       "resolver merge waiting for resolve-check"]),
                              (accepted, ["wait", "1", "001-add-dark-mode", "approved",
                                          "owner: merge PR #5, or give feedback"]),
                              (None, ["wait", "1", "001-add-dark-mode", "approved",
                                      "owner: merge PR #5, or give feedback"])):
            with self.subTest(small_conflict=conflict):
                self.write_job(stage="approved", pr=5, small_conflict=conflict)
                res = self.job("queue")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(res.stdout.splitlines()[0].split("\t"), row)

    def test_parked_job_frees_the_slot(self):
        self.add_issue(2, "Fix the login page")
        for stage in ("needs-info", "needs-human"):
            with self.subTest(stage=stage):
                self.write_job(stage=stage)
                res = self.job("create", "2")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.job_dir(res.stdout.strip()).joinpath("job.json").unlink()

    def test_a_job_json_symlink_loop_is_skipped(self):
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build")
        path = self.job_dir("001-add-dark-mode") / "job.json"
        path.unlink()
        path.symlink_to("job.json")
        res = self.job("create", "2")
        self.assertEqual(res.returncode, 0, res.stderr)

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
        for value in (1, 2, 3, 10, *INVALID):
            self.set_config(concurrency=value)
            res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
            line = next(l for l in res.stdout.splitlines() if "concurrency" in l)
            ok = value in (1, 2, 3, 10) and value is not True
            self.assertEqual(line.startswith("ok"), ok, f"{value!r}: {line}")
            self.assertIn("positive whole number", line)
            if not ok:
                self.assertIn("positive whole number (1 or more)", line)


    def test_guard_tests_fail_without_require_slot_check(self):
        self.patch_job("require(len(busy) < CONCURRENCY,", "require(True,")
        with self.assertRaises(AssertionError):
            third_job_is_held_at_2(self)

    def test_guard_tests_fail_without_validation(self):
        self.patch_job("require(isinstance(CONCURRENCY, int) and not isinstance(CONCURRENCY, bool) "
                       "and CONCURRENCY >= 1,", "require(True,")
        with self.assertRaises(AssertionError):
            invalid_values_are_refused(self)


class UnsearchableJobFolderTest(Env):
    def setUp(self):
        super().setUp()
        self.add_issue(1, "Add dark mode to the app")
        self.add_issue(2, "Fix the login page")
        self.write_job(stage="build")
        folder = self.job_dir("001-add-dark-mode")
        self.addCleanup(folder.chmod, 0o755)
        folder.chmod(0o000)
        try:
            (folder / "job.json").stat()
        except PermissionError:
            return
        self.skipTest("the job folder is still searchable (running as root)")

    def assertRefused(self, res):
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(len(res.stderr.splitlines()), 1, res.stderr)
        self.assertIn("factory/jobs/001-add-dark-mode", res.stderr)
        self.assertIn("chmod u+rwx", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_create(self):
        before = {p.name for p in (self.repo / "factory" / "jobs").iterdir()}
        self.assertRefused(self.job("create", "2"))
        self.assertEqual({p.name for p in (self.repo / "factory" / "jobs").iterdir()}, before)

    def test_next(self):
        self.assertRefused(self.job("next", "001-add-dark-mode"))


if __name__ == "__main__":
    unittest.main()
