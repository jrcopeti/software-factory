"""preflight's brain checks, on a fake brain (a clone of a bare fake remote) under a temporary HOME."""

import json
import os
import shutil
import subprocess
import sys
import unittest

from tests.harness import SOURCE, Env

GIT_LOG = '''#!/bin/sh
echo "$@" >> "$GIT_LOG"
exec "{git}" "$@"
'''
USAGE_ONLY_PREFLIGHT = "#!/usr/bin/env python3\nimport sys\nif sys.argv[1:]:\n    sys.exit('Usage: preflight [--planning]')\nprint('old preflight ran')\n"


class BrainTest(Env):
    def setUp(self):
        super().setUp()
        self.remote = self.tmp / "brain-remote.git"
        self.brain = self.tmp / "mybrain"  # HOME is self.tmp, so this is ~/mybrain
        self.run_cmd(["git", "init", "-q", "--bare", self.remote], cwd=self.tmp)
        self.run_cmd(["git", "clone", "-q", self.remote, self.brain], cwd=self.tmp)
        self.commit(self.brain, "taste.md", "taste\n")
        (self.brain / "guidelines").mkdir()
        (self.brain / "intents").mkdir()
        (self.brain / "inbox").mkdir()
        self.commit(self.brain, "intents/a.md", "intent\n")  # so the template's leak_extra globs both match
        self.commit(self.brain, "inbox/one", "inbox\n")
        self.commit(self.brain, "guidelines/tests.md", "tests\n")
        self.git("push", "-q", "-u", "origin", "main", cwd=self.brain)
        self.other = self.tmp / "other"
        self.run_cmd(["git", "clone", "-q", self.remote, self.other], cwd=self.tmp)
        self.git_log = self.tmp / "git.log"
        shim = self.tmp / "fakebin" / "git"
        real = shutil.which("git", path=os.environ["PATH"])
        shim.write_text(GIT_LOG.format(git=real))
        shim.chmod(0o755)
        self.env["GIT_LOG"] = str(self.git_log)
        self.set_brain("~/mybrain")
        self.set_config(escalate_paths=[".github/*"])  # so the escalate_paths warning stays out of the no-warn tests
        hooks = self.repo / ".git" / "hooks"  # and so does the one about a missing pre-push hook
        hooks.mkdir(exist_ok=True)
        (hooks / "pre-push").write_text("#!/bin/sh\nexec factory/bin/leak-push\n")
        (hooks / "pre-push").chmod(0o755)

    def commit(self, repo, name, text):
        (repo / name).write_text(text)
        self.git("add", name, cwd=repo)
        self.git("commit", "-q", "-m", name, cwd=repo)

    def set_brain(self, path, **changes):
        block = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        block.update(path=path, **changes)
        self.set_config(brain=block)

    def preflight(self, *args):
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", *args])

    def brain_lines(self, res):
        return [l for l in res.stdout.splitlines() if "brain" in l]

    def fetches(self):
        log = self.git_log.read_text().splitlines() if self.git_log.exists() else []
        return [l for l in log if (" fetch" in l or l.startswith("fetch")) and str(self.repo) not in l]  # not the base fetch

    def push_remote_commit(self, name="more.md"):
        self.commit(self.other, name, "more\n")
        self.git("push", "-q", cwd=self.other)

    def head(self, repo):
        return self.git("rev-parse", "HEAD", cwd=repo)

    def test_no_block_or_null_path_prints_nothing(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        del config["brain"]
        path.write_text(json.dumps(config))
        base = self.preflight()
        self.assertEqual([], self.brain_lines(base))
        self.set_brain(None)
        res = self.preflight()
        self.assertEqual([], self.brain_lines(res))
        self.assertEqual(base.returncode, res.returncode)
        self.assertEqual(base.stdout, res.stdout)
        self.assertEqual([], self.fetches())

    def test_home_path_is_expanded(self):
        res = self.preflight()
        self.assertFalse([l for l in self.brain_lines(res) if l.startswith("FAIL")], res.stdout)
        self.assertEqual(1, len(self.fetches()))

    def test_absolute_path_fails(self):
        self.set_brain(str(self.brain))
        res = self.preflight()
        self.assertEqual(1, res.returncode)
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "~/" in l], res.stdout)
        self.assertEqual([], self.fetches())

    def test_missing_directory_and_plain_file_fail(self):
        (self.tmp / "afile").write_text("x")
        for path in ("~/nothing", "~/afile"):
            self.set_brain(path)
            res = self.preflight()
            fails = [l for l in res.stdout.splitlines() if l.startswith("FAIL") and str(self.tmp / path[2:]) in l]
            self.assertTrue(fails, res.stdout)

    def test_a_rules_glob_matching_nothing_fails(self):
        self.set_brain("~/mybrain", rules=["taste.md", "nope/*.md"])
        res = self.preflight()
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "nope/*.md" in l], res.stdout)

    def test_rules_must_stay_inside_the_brain(self):
        (self.tmp / "outside.md").write_text("x")
        (self.brain / "link.md").symlink_to(self.tmp / "outside.md")
        for rule in ("/etc/*", "~/x.md", "../outside.md", "guidelines/../../outside.md", "link.md"):
            self.set_brain("~/mybrain", rules=["taste.md", rule])
            res = self.preflight()
            self.assertNotIn("Traceback", res.stderr)
            self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and rule in l], (rule, res.stdout))
            self.assertEqual([], self.fetches(), rule)

    def test_leak_extra_must_stay_inside_the_brain(self):
        (self.tmp / "outside.md").write_text("x")
        (self.brain / "link.md").symlink_to(self.tmp / "outside.md")
        for rule in ("../x", "/abs/*", "~/x", "link.md"):
            self.set_brain("~/mybrain", leak_extra=[rule])
            res = self.preflight()
            self.assertNotIn("Traceback", res.stderr)
            self.assertEqual(1, res.returncode, (rule, res.stdout))
            self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "leak_extra" in l], (rule, res.stdout))

    def test_leak_extra_bad_type_fails(self):
        for extra in ("inbox/*", [1], None):
            self.set_brain("~/mybrain", leak_extra=extra)
            res = self.preflight()
            self.assertEqual(1, res.returncode, res.stdout)
            self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "leak_extra" in l], res.stdout)

    def test_leak_extra_matching_nothing_only_warns(self):
        base = self.preflight()
        self.set_brain("~/mybrain", leak_extra=["nope/*.md"])
        res = self.preflight()
        self.assertEqual(base.returncode, res.returncode, res.stdout)
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "leak_extra" in l], res.stdout)
        self.assertFalse([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "leak_extra" in l], res.stdout)

    def test_bad_types_fail_without_a_crash(self):
        for path, rules in ((5, ["taste.md"]), ("~/mybrain", "taste.md")):
            self.set_brain(path, rules=rules)
            res = self.preflight()
            self.assertNotIn("Traceback", res.stderr)
            self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "brain" in l], res.stdout)

    def test_a_non_string_rules_entry_fails_without_a_crash(self):
        for rules in ([1], ["taste.md", None]):
            self.set_brain("~/mybrain", rules=rules)
            res = self.preflight()
            self.assertNotEqual(0, res.returncode)
            self.assertNotIn("Traceback", res.stdout + res.stderr)
            self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "rules" in l], res.stdout)

    def test_a_timeout_on_a_local_git_call_warns(self):
        # the shim hangs on every call but fetch, and the copied preflight's timeout is cut to two seconds:
        # short next to the shim's sleep, long enough for a real git call while the other test workers run
        real = shutil.which("git", path=os.environ["PATH"])
        shim = self.tmp / "fakebin" / "git"
        shim.write_text(f'#!/bin/sh\ncase " $*" in *" rev-parse @{{u}}"*) sleep 5;; esac\nexec "{real}" "$@"\n')
        path = self.repo / "factory" / "bin" / "preflight"
        text = path.read_text()
        self.assertIn("timeout=30", text)
        path.write_text(text.replace("timeout=30", "timeout=2"))
        base = self.preflight("--offline")
        res = self.preflight()
        self.assertNotIn("Traceback", res.stdout + res.stderr)
        self.assertEqual(base.returncode, res.returncode)
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "brain" in l and "timed out" in l], res.stdout)
        self.assertFalse([l for l in res.stdout.splitlines() if l.startswith("FAIL") and "brain" in l], res.stdout)

    def test_behind_checkout_is_fast_forwarded(self):
        self.push_remote_commit()
        self.preflight()
        self.assertEqual(self.head(self.other), self.head(self.brain))

    def hold_setup(self, name="more.md", **fields):
        self.push_remote_commit(name)
        self.write_job("001-a-job", **fields)

    def test_a_running_job_with_a_pin_holds_the_fast_forward(self):
        before = self.head(self.brain)
        self.hold_setup(brain={"commit": before, "files": [], "added": []}, stage="build")
        res = self.preflight()
        self.assertEqual(1, len(self.fetches()))
        self.assertEqual(before, self.head(self.brain))
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "001-a-job" in l], res.stdout)

    def test_no_hold_without_a_running_pinned_job(self):
        pin = {"commit": self.head(self.brain), "files": [], "added": []}
        cases = {"needs-human": dict(brain=pin, stage="needs-human"),
                 "needs-human ended": dict(brain=pin, stage="needs-human", ended="2026-01-02T00:00:00Z"),
                 "ended": dict(brain=pin, stage="merged", ended="2026-01-02T00:00:00Z"),
                 "no brain key": dict(stage="build")}
        for name, fields in cases.items():
            with self.subTest(name):
                self.hold_setup(name=f"{name}.md".replace(" ", "-"), **fields)
                res = self.preflight()
                self.assertEqual(self.head(self.other), self.head(self.brain), res.stdout)
                self.assertNotIn("holds", res.stdout)
                shutil.rmtree(self.job_dir("001-a-job"))

    def test_a_bad_job_json_warns_and_does_not_fail(self):
        (self.job_dir("001-a-job")).mkdir(parents=True)
        (self.job_dir("001-a-job") / "job.json").write_text("{not json")
        self.push_remote_commit()
        res = self.preflight()
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "001-a-job" in l], res.stdout)
        self.assertNotIn("Traceback", res.stderr)
        self.assertEqual(self.head(self.other), self.head(self.brain))

    def test_a_truncated_job_json_warns_without_a_traceback(self):
        self.write_job("001-a-job", stage="build", brain={"commit": self.head(self.brain), "files": [], "added": []})
        path = self.job_dir("001-a-job") / "job.json"
        text = path.read_text()
        path.write_text(text[:len(text) // 2])
        self.push_remote_commit()
        res = self.preflight()
        self.assertIn("warn brain: could not read 001-a-job/job.json, so it is not counted as holding the brain",
                      res.stdout.splitlines())
        self.assertNotIn("Traceback", res.stdout + res.stderr)
        self.assertEqual(self.head(self.other), self.head(self.brain))

    def test_a_job_json_that_nests_too_deep_warns_without_a_traceback(self):
        self.job_dir("001-a-job").mkdir(parents=True)
        (self.job_dir("001-a-job") / "job.json").write_text("[" * 200000)
        self.push_remote_commit()
        res = self.preflight()
        self.assertIn("warn brain: could not read 001-a-job/job.json, so it is not counted as holding the brain",
                      res.stdout.splitlines())
        self.assertNotIn("Traceback", res.stdout + res.stderr)
        self.assertEqual(self.head(self.other), self.head(self.brain))

    def test_an_unsearchable_job_folder_warns_without_a_traceback(self):
        self.write_job("001-a-job", stage="build", brain={"commit": self.head(self.brain), "files": [], "added": []})
        folder = self.job_dir("001-a-job")
        self.addCleanup(folder.chmod, 0o755)
        folder.chmod(0o000)
        try:
            (folder / "job.json").stat()
        except PermissionError:
            pass
        else:
            self.skipTest("the job folder is still searchable (running as root)")
        self.push_remote_commit()
        res = self.preflight()
        self.assertIn("warn brain: could not read 001-a-job/job.json, so it is not counted as holding the brain",
                      res.stdout.splitlines())
        self.assertNotIn("Traceback", res.stdout + res.stderr)
        self.assertEqual(self.head(self.other), self.head(self.brain))

    def test_a_config_without_a_key_preflight_never_reads_still_fast_forwards(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        del config["branch_types"]
        path.write_text(json.dumps(config))
        self.push_remote_commit()
        res = self.preflight()
        self.assertNotIn("Traceback", res.stdout + res.stderr)
        self.assertEqual(self.head(self.other), self.head(self.brain))

    def test_offline_with_a_holding_job_runs_no_fetch(self):
        self.hold_setup(brain={"commit": self.head(self.brain), "files": [], "added": []}, stage="build")
        self.preflight("--offline")
        self.assertEqual([], self.fetches())

    def test_untracked_file_does_not_block_the_fast_forward(self):
        (self.brain / "scratch.txt").write_text("x")
        self.push_remote_commit()
        res = self.preflight()
        self.assertEqual(self.head(self.other), self.head(self.brain))
        self.assertNotIn("warn", res.stdout)

    def test_tracked_change_is_left_alone_with_a_warning(self):
        (self.brain / "taste.md").write_text("edited\n")
        before = self.head(self.brain)
        base = self.preflight("--offline").returncode
        self.push_remote_commit()
        res = self.preflight()
        self.assertEqual(before, self.head(self.brain))
        self.assertEqual("edited\n", (self.brain / "taste.md").read_text())
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn")], res.stdout)
        self.assertEqual(base, res.returncode)

    def test_diverged_checkout_is_left_alone_with_a_warning(self):
        self.commit(self.brain, "local.md", "local\n")
        before = self.head(self.brain)
        self.push_remote_commit()
        base = self.preflight("--offline").returncode
        res = self.preflight()
        self.assertEqual(before, self.head(self.brain))
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "diverged" in l], res.stdout)
        self.assertEqual(base, res.returncode)

    def test_a_brain_inside_another_repo_is_not_touched(self):
        sub = self.brain / "sub"
        sub.mkdir()
        (sub / "taste.md").write_text("t\n")
        (sub / "guidelines").mkdir()
        (sub / "guidelines" / "a.md").write_text("a\n")
        self.set_brain("~/mybrain/sub")
        self.push_remote_commit()
        before = self.head(self.brain)
        res = self.preflight()
        self.assertEqual(before, self.head(self.brain))
        self.assertEqual([], self.fetches())
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "root" in l], res.stdout)

    def test_up_to_date_checkout_prints_no_warning(self):
        self.assertNotIn("warn", self.preflight().stdout)

    def test_failing_fetch_warns_and_passes(self):
        base = self.preflight("--offline").returncode
        shutil.rmtree(self.remote)
        before = self.head(self.brain)
        res = self.preflight()
        self.assertTrue([l for l in res.stdout.splitlines() if l.startswith("warn") and "fetch" in l], res.stdout)
        self.assertEqual(base, res.returncode)
        self.assertEqual(before, self.head(self.brain))

    def test_offline_runs_no_fetch_and_moves_nothing(self):
        self.push_remote_commit()
        before = self.head(self.brain)
        for args in (["--offline"], ["--offline", "--planning"], ["--planning", "--offline"]):
            res = self.preflight(*args)
            self.assertNotIn("Usage", res.stderr)
        self.assertEqual([], self.fetches())
        self.assertEqual(before, self.head(self.brain))
        self.set_brain("~/mybrain", rules=["nope/*.md"])
        self.assertIn("FAIL", self.preflight("--offline").stdout)

    def test_usage_for_other_arguments(self):
        for args in (["--bogus"], ["--offline", "--offline"], ["--planning", "x"]):
            res = self.preflight(*args)
            self.assertNotEqual(0, res.returncode)
            self.assertIn("--offline", res.stderr)

    def sf(self, *args):
        return self.run_cmd([sys.executable, SOURCE / "bin" / "software-factory", *args])

    def test_doctor_runs_no_fetch_and_moves_nothing(self):
        self.push_remote_commit()
        before = self.head(self.brain)
        res = self.sf("doctor", self.repo)
        self.assertIn("preflight", res.stdout)
        self.assertEqual([], self.fetches())
        self.assertEqual(before, self.head(self.brain))

    def doctor_brain(self):
        res = self.sf("doctor", self.repo)
        self.assertEqual([], self.fetches())
        self.assertFalse([l for l in self.git_log.read_text().splitlines() if l.startswith(("pull", "merge"))])
        lines = [l for l in res.stdout.splitlines() if l.startswith(("brain:", "problem: brain:"))]
        self.assertEqual(1, len(lines), res.stdout)
        return res, lines[0]

    def summary(self, res):
        return res.returncode, [l for l in res.stdout.splitlines() if l.startswith("doctor:")]

    def test_doctor_brain_off(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        del config["brain"]
        path.write_text(json.dumps(config))
        self.assertEqual("brain: off", self.doctor_brain()[1])
        self.set_brain(None)
        self.assertEqual("brain: off", self.doctor_brain()[1])

    def test_doctor_brain_reads_only_the_last_fetch(self):
        short = self.git("rev-parse", "--short", "HEAD", cwd=self.brain)
        self.set_brain(None)
        off, _ = self.doctor_brain()
        self.set_brain("~/mybrain")
        res, line = self.doctor_brain()
        self.assertEqual(f"brain: {short}, 0 behind origin/main as of the last fetch", line)
        self.assertEqual(self.summary(off), self.summary(res))
        before = self.head(self.brain)
        self.push_remote_commit()
        self.assertEqual(f"brain: {short}, 0 behind origin/main as of the last fetch", self.doctor_brain()[1])
        self.git("fetch", "-q", cwd=self.brain)
        self.git_log.write_text("")
        self.assertEqual(f"brain: {short}, 1 behind origin/main as of the last fetch", self.doctor_brain()[1])
        self.assertEqual(before, self.head(self.brain))

    def test_doctor_brain_without_an_upstream(self):
        short = self.git("rev-parse", "--short", "HEAD", cwd=self.brain)
        self.git("branch", "--unset-upstream", cwd=self.brain)
        self.assertEqual(f"brain: {short}, no upstream", self.doctor_brain()[1])

    def test_doctor_brain_that_is_not_a_checkout(self):
        shutil.rmtree(self.brain / ".git")
        self.assertEqual("brain: no commit (not a git checkout)", self.doctor_brain()[1])

    def test_doctor_brain_path_not_checked(self):
        self.set_brain(str(self.brain))
        self.assertEqual("brain: not checked (brain.path is not a ~/ path)", self.doctor_brain()[1])

    def test_doctor_brain_missing_is_a_problem(self):
        self.set_brain(None)
        off, _ = self.doctor_brain()
        self.set_brain("~/nothing")
        res, line = self.doctor_brain()
        self.assertEqual("problem: brain: missing (~/nothing)", line)
        self.assertNotIn(str(self.tmp), line)
        self.assertEqual(1, res.returncode)
        self.assertEqual(1, len([l for l in res.stdout.splitlines() if l.startswith("problem: brain:")]))
        count = lambda r: int(r.stdout.split("doctor: ")[-1].split(" ")[0]) if "problem(s)" in r.stdout else 0
        self.assertGreater(count(res), count(off))

    def test_doctor_falls_back_for_an_older_preflight(self):
        pre = self.repo / "factory" / "bin" / "preflight"
        pre.write_text(USAGE_ONLY_PREFLIGHT)
        res = self.sf("doctor", self.repo)
        self.assertIn("old preflight ran", res.stdout)
        self.assertNotIn("preflight failed", res.stdout)

    def test_harness_drops_the_brain_block(self):
        self.assertIn("brain", json.loads((SOURCE / "templates" / "config.json").read_text()))
        source = json.loads((SOURCE / "factory" / "config.json").read_text())
        source["brain"] = {"path": "~/x"}
        # a second harness repo built from a source config that has `brain` set
        import tests.harness as harness
        real = harness.SOURCE
        fake = self.tmp / "source"
        shutil.copytree(real / "factory" / "bin", fake / "factory" / "bin")
        (fake / "factory" / "config.json").write_text(json.dumps(source))
        (fake / "templates").mkdir()
        shutil.copy2(real / "templates" / "config.json", fake / "templates" / "config.json")
        harness.SOURCE = fake
        try:
            self.addCleanup(setattr, harness, "SOURCE", real)
            shutil.rmtree(self.repo)
            self.run_cmd(["git", "init", "-q", "--bare", self.tmp / "o2.git"], cwd=self.tmp)
            self.origin = self.tmp / "o2.git"
            self.build_repo()
        finally:
            harness.SOURCE = real
        self.assertNotIn("brain", json.loads((self.repo / "factory" / "config.json").read_text()))


if __name__ == "__main__":
    unittest.main()
