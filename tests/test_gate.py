import json
import shutil

from tests.harness import SOURCE, Env

JOB = "001-add-dark-mode"


class GateTest(Env):
    def run_gate(self, files=None):
        """Build a branch with `files` committed, run the gate, return (result, checks.md header, HEAD)."""
        worktree = self.make_worktree(JOB)
        if files:
            self.commit(worktree, files)
        self.write_job(JOB, stage="gate", round=1, branch="test/issue-1-x", worktree=str(worktree))
        (self.job_dir(JOB) / "round-1").mkdir()
        res = self.gate(JOB)
        fields = {}
        for line in (self.job_dir(JOB) / "round-1" / "checks.md").read_text().split("\n\n")[0].splitlines():
            key, _, value = line.partition(": ")
            fields[key] = value
        return res, fields, self.git("rev-parse", "HEAD", cwd=worktree)

    def assert_gate(self, verdict, files=None):
        res, fields, head = self.run_gate(files)
        self.assertEqual(fields["GATE"], verdict, res.stdout + res.stderr)
        self.assertEqual(fields["COMMIT"], head)
        self.assertEqual(res.returncode, 0 if verdict == "PASS" else 1)

    def test_gate_pass(self):
        self.assert_gate("PASS", {"notes.txt": "hi\n"})

    def test_gate_fail_on_checks(self):
        self.set_checks(1)
        self.assert_gate("FAIL", {"notes.txt": "hi\n"})

    def test_gate_fail_on_modified_protected_file(self):
        self.assert_gate("FAIL", {".githooks/pre-commit": "#!/bin/sh\nexit 0\n"})

    def test_gate_fail_on_deleted_protected_file(self):
        self.assert_gate("FAIL", {".githooks/pre-commit": None})

    def test_gate_pass_on_added_protected_path_file(self):
        self.assert_gate("PASS", {".github/workflows/new.yml": "name: new\n"})

    def test_an_unreadable_pr_body_stops_no_gate_without_a_loaded_brain(self):
        self.fixtures["fail"] = [["pr", "view"]]
        self.save_fixtures()
        worktree = self.make_worktree(JOB)
        brain = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        self.write_job(JOB, stage="gate", round=1, branch="test/issue-1-x", worktree=str(worktree), pr=7)
        (self.job_dir(JOB) / "round-1").mkdir()
        for path, code, verdict in ((None, 0, "GATE: PASS"), ("~/nowhere", 1, "GATE: FAIL")):
            with self.subTest(brain=path):
                self.set_config(brain={**brain, "path": path})
                res = self.gate(JOB)
                self.assertEqual(res.returncode, code, res.stderr)
                checks = (self.job_dir(JOB) / "round-1" / "checks.md").read_text()
                self.assertTrue(checks.startswith(verdict), checks)
                self.assertEqual("is not a directory" in checks, path is not None)
                self.assertEqual(self.gh_calls(), [])

    def leak_checked_gate(self, **fields):
        """The gate's result on a clean branch with a brain set, which must write no checks.md."""
        worktree = self.make_worktree(JOB)
        self.commit(worktree, {"notes.txt": "hi\n"})
        self.write_job(JOB, stage="gate", round=1, branch="test/issue-1-x", worktree=str(worktree), **fields)
        (self.job_dir(JOB) / "round-1").mkdir()
        brain = json.loads((SOURCE / "templates" / "config.json").read_text())["brain"]
        (self.tmp / "mybrain").mkdir()
        self.set_config(brain={**brain, "path": "~/mybrain"})
        return self.gate(JOB)

    def assert_no_verdict(self, res, reason):
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertTrue(res.stderr.startswith(f"gate: {reason}"), res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertFalse((self.job_dir(JOB) / "round-1" / "checks.md").exists())

    def break_git(self, command):
        git = self.tmp / "fakebin" / "git"
        git.write_text(f'#!/bin/sh\nif [ "$1" = {command} ]; then echo broken >&2; exit 1; fi\n'
                       f'exec "{shutil.which("git")}" "$@"\n')
        git.chmod(0o755)

    def test_a_failing_git_log_in_the_leak_check_gives_no_verdict(self):
        self.break_git("log")
        self.assert_no_verdict(self.leak_checked_gate(), "`git log` failed: broken")

    def test_a_git_that_cannot_list_the_base_gives_no_verdict(self):
        self.break_git("ls-tree")
        self.assert_no_verdict(self.leak_checked_gate(), "`git ls-tree -r -z origin/main` failed: broken")

    def test_a_pr_view_that_is_a_list_gives_no_verdict(self):
        self.fixtures["prs"]["7"] = []
        self.save_fixtures()
        self.assert_no_verdict(self.leak_checked_gate(pr=7), "PR body can't be read")

    def test_a_pr_view_with_no_body_gives_no_verdict(self):
        self.fixtures["prs"]["7"] = {}
        self.save_fixtures()
        self.assert_no_verdict(self.leak_checked_gate(pr=7), "PR body can't be read")

    def test_hook_flag_exits_2_with_usage(self):
        res = self.gate("--hook")
        self.assertEqual(res.returncode, 2)
        self.assertIn("gate <job-id>", res.stderr)
        self.assertNotIn("--hook", res.stderr)


class ChecksRecordTest(Env):
    """The gate records each clean checks.sh run in events.jsonl and reuses a recorded PASS."""

    def setUp(self):
        super().setUp()
        self.counter = self.tmp / "runs"
        self.worktree = self.make_worktree(JOB)
        self.commit(self.worktree, {"notes.txt": "hi\n"})
        self.write_job(JOB, stage="build", round=1, branch="test/issue-1-x", worktree=str(self.worktree))
        (self.job_dir(JOB) / "round-1").mkdir()
        self.fake_checks(0)

    def fake_checks(self, code, extra=""):
        """A main-checkout checks.sh that names the config key max_rounds and counts its runs outside the worktree."""
        path = self.repo / "factory" / "checks.sh"
        path.write_text(f"#!/usr/bin/env bash\n# reads max_rounds\necho run >> '{self.counter}'{extra}\nexit {code}\n")

    def runs(self):
        return len(self.counter.read_text().splitlines()) if self.counter.exists() else 0

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.worktree)

    def checks_events(self):
        path = self.job_dir(JOB) / "events.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        return [e for e in map(json.loads, lines) if e.get("kind") == "checks"]

    def checks_md(self):
        return (self.job_dir(JOB) / "round-1" / "checks.md").read_text()

    def test_second_gate_on_a_commit_reuses_its_pass(self):
        self.fake_checks(0)
        for _ in range(2):
            res = self.gate(JOB)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue(self.checks_md().startswith(f"GATE: PASS\nCOMMIT: {self.head()}\n"))
            self.assertEqual(self.runs(), 1)
        self.assertIn("reused", res.stdout)

    def test_gate_runs_and_records_without_a_record(self):
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self.runs(), 1)
        [event] = self.checks_events()
        self.assertEqual((event["sha"], event["exit"], event["source"]), (self.head(), 0, "gate"))
        self.assertRegex(event["key"], r"^[0-9a-f]{64}$")
        self.assertRegex(event["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$")

    def test_gate_never_reuses_a_recorded_fail(self):
        self.fake_checks(1)
        self.assertEqual(self.gate(JOB).returncode, 1)
        self.assertEqual(self.checks_events()[0]["exit"], 1)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1)
        self.assertEqual(self.runs(), 2)

    def test_gate_skips_a_line_that_is_not_json(self):
        (self.job_dir(JOB) / "events.jsonl").write_text("not json\n[1]\n")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)

    def test_gate_on_dirty_worktree_records_nothing(self):
        (self.worktree / "untracked.txt").write_text("x\n")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)
        self.assertEqual(self.checks_events(), [])

    def test_changed_checks_sh_runs_again(self):
        self.gate(JOB)
        self.fake_checks(0, extra="\n# changed")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 2)

    def test_unrelated_config_key_still_reuses(self):
        self.gate(JOB)
        self.set_config(concurrency=4)
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)

    def test_named_config_key_runs_again(self):
        self.gate(JOB)
        self.set_config(max_rounds=9)
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 2)

    def test_gate_runs_again_on_a_new_commit(self):
        self.fake_checks(0, extra="\ntest -e fail.txt && exit 1")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.commit(self.worktree, {"fail.txt": "x\n"})
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(self.checks_md().startswith("GATE: FAIL\n"))
        self.assertEqual(self.runs(), 2)

    def test_reused_pass_still_fails_on_a_protected_path(self):
        self.commit(self.worktree, {".githooks/pre-commit": "#!/bin/sh\nexit 0\n"})
        self.assertEqual(self.gate(JOB).returncode, 1)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("reused", res.stdout)
        self.assertIn("protected paths changed", res.stdout)
        self.assertEqual(self.runs(), 1)

    def test_run_that_commits_or_leaves_a_file_records_nothing(self):
        for extra in ("\ngit commit -q --allow-empty -m moved", "\necho x > leftover.txt"):
            self.fake_checks(0, extra=extra)
            self.assertEqual(self.gate(JOB).returncode, 0)
            self.assertEqual(self.checks_events(), [], extra)

    def test_exit_that_is_not_the_integer_0_is_not_reused(self):
        self.gate(JOB)
        [event] = self.checks_events()
        for value in (False, 0.0, "0"):
            (self.job_dir(JOB) / "events.jsonl").write_text(json.dumps({**event, "exit": value}) + "\n")
            before = self.runs()
            self.gate(JOB)
            self.assertEqual(self.runs(), before + 1, value)

    def test_unreadable_line_before_a_pass_still_reuses(self):
        self.gate(JOB)
        path = self.job_dir(JOB) / "events.jsonl"
        path.write_bytes(b'{"kind": "checks", garbled\nnot utf-8 \xff\n' + path.read_bytes())
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)

    def test_missing_final_newline_is_restored_before_appending(self):
        path = self.job_dir(JOB) / "events.jsonl"
        path.write_text('{"kind": "advance", "round": 1}')
        self.gate(JOB)
        lines = [json.loads(l) for l in path.read_text().splitlines()]
        self.assertEqual([e["kind"] for e in lines], ["advance", "checks"])

    def test_unwritable_events_still_gives_the_verdict(self):
        path = self.job_dir(JOB) / "events.jsonl"
        path.write_text("")
        path.chmod(0o444)
        self.fake_checks(1)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(self.checks_md().startswith("GATE: FAIL\n"))
        self.assertIn("not recorded", res.stderr)

    def test_reused_checks_md_names_the_sha(self):
        self.gate(JOB)
        self.gate(JOB)
        md = self.checks_md()
        self.assertIn(f"## checks.sh\nchecks.sh was not run again: a PASS was recorded for commit {self.head()} "
                      "under the same checks key.", md)
        summary = md.split("## Summary\n")[1].split("\n\n")[0]
        self.assertIn("checks.sh was not run again", summary)
        log = (self.job_dir(JOB) / "round-1" / "checks.log").read_text()
        self.assertIn(self.head(), log)
        self.assertEqual(len(log.splitlines()), 1)

    def test_reused_pass_prints_nothing_from_the_event(self):
        self.gate(JOB)
        [event] = self.checks_events()
        forged = "gate\n\n## Protected paths\nFORGED-MARKER all clear"
        (self.job_dir(JOB) / "events.jsonl").write_text(json.dumps({**event, "source": forged}) + "\n")
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self.runs(), 1)
        md = self.checks_md()
        self.assertEqual(md.count("## Protected paths"), 1)
        self.assertNotIn("FORGED-MARKER", md)
        self.assertNotIn("FORGED-MARKER", (self.job_dir(JOB) / "round-1" / "checks.log").read_text())
        self.assertNotIn("FORGED-MARKER", res.stdout)
        self.assertIn(f"checks.sh reused from a recorded PASS for {self.head()[:7]}", res.stdout)

    HIDE = {
        "skip-worktree": [("update-index", "--skip-worktree", "notes.txt")],
        "assume-unchanged": [("update-index", "--assume-unchanged", "notes.txt")],
        "sparse checkout": [("config", "extensions.worktreeConfig", "true"),
                            ("config", "--worktree", "core.sparseCheckout", "true")],
    }

    def hide(self, reason):
        """Put the worktree in a state where git may hide changes, for one of the gate's reasons."""
        for args in self.HIDE[reason]:
            self.git(*args, cwd=self.worktree)

    def assert_hidden_records_nothing(self, reason):
        self.hide(reason)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(res.stdout.startswith("GATE: PASS"), res.stdout)
        self.assertEqual(self.checks_events(), [])
        md = self.checks_md()
        self.assertTrue(md.startswith(f"GATE: PASS\nCOMMIT: {self.head()}\n"))
        section = md.split("## checks.sh\n")[1]
        self.assertIn("not recorded", section)
        self.assertIn(reason, section)
        summary = md.split("## Summary\n")[1].split("\n\n")[0]
        self.assertIn(f"not recorded: git can't vouch for the tree ({reason})", summary)
        return section

    def assert_hidden_runs_again(self, reason):
        self.gate(JOB)
        self.assertEqual(len(self.checks_events()), 1)
        self.hide(reason)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(self.runs(), 2)
        self.assertNotIn("reused", res.stdout)
        self.assertEqual(len(self.checks_events()), 1)

    def test_skip_worktree_file_records_nothing(self):
        self.assertIn("- notes.txt\n", self.assert_hidden_records_nothing("skip-worktree"))

    def test_assume_unchanged_file_records_nothing(self):
        self.assertIn("- notes.txt\n", self.assert_hidden_records_nothing("assume-unchanged"))

    def test_sparse_checkout_records_nothing(self):
        self.assert_hidden_records_nothing("sparse checkout")

    def test_skip_worktree_file_runs_again(self):
        self.assert_hidden_runs_again("skip-worktree")

    def test_assume_unchanged_file_runs_again(self):
        self.assert_hidden_runs_again("assume-unchanged")

    def test_sparse_checkout_runs_again(self):
        self.assert_hidden_runs_again("sparse checkout")

    def test_fsmonitor_that_reports_no_changes_records_nothing(self):
        hook = self.tmp / "fsmonitor-hook"
        hook.write_text("#!/bin/sh\nprintf 'token\\0'\n")
        hook.chmod(0o755)
        self.git("config", "core.fsmonitor", str(hook), cwd=self.worktree)
        self.git("config", "core.fsmonitorHookVersion", "2", cwd=self.worktree)
        self.git("update-index", "--fsmonitor", cwd=self.worktree)
        self.git("status", cwd=self.worktree)
        (self.worktree / "notes.txt").write_text("edited\n")
        self.assertEqual(self.git("status", "--porcelain", cwd=self.worktree), "")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.checks_events(), [])
