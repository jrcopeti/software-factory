import json
import sys

from tests.harness import Env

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


class ChecksRecordTest(Env):
    """The hook records each clean checks.sh run in events.jsonl; the gate reuses a recorded PASS."""

    def setUp(self):
        super().setUp()
        self.counter = self.tmp / "runs"
        self.worktree = self.make_worktree(JOB)
        self.commit(self.worktree, {"notes.txt": "hi\n"})
        self.write_job(JOB, stage="build", round=1, branch="test/issue-1-x", worktree=str(self.worktree))
        (self.job_dir(JOB) / "round-1").mkdir()
        self.transcript = self.tmp / "transcript.jsonl"
        self.transcript.write_text(json.dumps({"message": {"content": f"Job: {JOB}. Build round 1."}}) + "\n")
        self.fake_checks(0)

    def fake_checks(self, code, extra=""):
        """A main-checkout checks.sh that names the config key max_rounds and counts its runs outside the worktree."""
        path = self.repo / "factory" / "checks.sh"
        path.write_text(f"#!/usr/bin/env bash\n# reads max_rounds\necho run >> '{self.counter}'{extra}\nexit {code}\n")

    def runs(self):
        return len(self.counter.read_text().splitlines()) if self.counter.exists() else 0

    def head(self):
        return self.git("rev-parse", "HEAD", cwd=self.worktree)

    def hook(self, stop_hook_active=False):
        event = {"agent_transcript_path": str(self.transcript)}
        if stop_hook_active:
            event["stop_hook_active"] = True
        return self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "gate", "--hook"],
                            stdin=json.dumps(event))

    def checks_events(self):
        path = self.job_dir(JOB) / "events.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        return [e for e in map(json.loads, lines) if e.get("kind") == "checks"]

    def checks_md(self):
        return (self.job_dir(JOB) / "round-1" / "checks.md").read_text()

    def test_gate_reuses_hook_pass(self):
        self.assertEqual(self.hook().returncode, 0)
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
        self.assertEqual(self.hook().returncode, 2)
        self.assertEqual(self.checks_events()[0]["exit"], 1)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1)
        self.assertEqual(self.runs(), 2)

    def test_gate_skips_a_line_that_is_not_json(self):
        (self.job_dir(JOB) / "events.jsonl").write_text("not json\n[1]\n")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)

    def test_hook_on_dirty_worktree_records_nothing(self):
        (self.worktree / "untracked.txt").write_text("x\n")
        self.assertEqual(self.hook().returncode, 0)
        self.assertEqual(self.runs(), 1)
        self.assertEqual(self.checks_events(), [])

    def test_changed_checks_sh_runs_again(self):
        self.hook()
        self.fake_checks(0, extra="\n# changed")
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 2)

    def test_unrelated_config_key_still_reuses(self):
        self.hook()
        self.set_config(concurrency=4)
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)

    def test_named_config_key_runs_again(self):
        self.hook()
        self.set_config(max_rounds=9)
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 2)

    def test_stop_hook_active_runs_records_and_exits_0(self):
        self.fake_checks(1)
        first = self.hook()
        self.assertEqual(first.returncode, 2)
        self.assertIn("factory/checks.sh fails", first.stderr)
        self.commit(self.worktree, {"notes.txt": "fixed\n"})
        second = self.hook(stop_hook_active=True)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.runs(), 2)
        self.assertEqual(self.checks_events()[-1]["sha"], self.head())
        self.assertEqual(self.checks_events()[-1]["source"], "hook")

    def test_stop_hook_active_exits_0_when_git_fails(self):
        for worktree in (self.tmp / "missing", self.tmp / "gh"):  # no such folder; a folder outside any repo
            self.write_job(JOB, stage="build", round=1, branch="test/issue-1-x", worktree=str(worktree))
            res = self.hook(stop_hook_active=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertNotEqual(self.hook().returncode, 0)

    def test_gate_runs_again_on_a_new_commit(self):
        self.fake_checks(0, extra="\ntest -e fail.txt && exit 1")
        self.assertEqual(self.hook().returncode, 0)
        self.commit(self.worktree, {"fail.txt": "x\n"})
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(self.checks_md().startswith("GATE: FAIL\n"))
        self.assertEqual(self.runs(), 2)

    def test_reused_pass_still_fails_on_a_protected_path(self):
        self.commit(self.worktree, {".githooks/pre-commit": "#!/bin/sh\nexit 0\n"})
        self.assertEqual(self.hook().returncode, 0)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("reused", res.stdout)
        self.assertIn("protected paths changed", res.stdout)
        self.assertEqual(self.runs(), 1)

    def test_run_that_commits_or_leaves_a_file_records_nothing(self):
        for extra in ("\ngit commit -q --allow-empty -m moved", "\necho x > leftover.txt"):
            self.fake_checks(0, extra=extra)
            self.assertEqual(self.hook().returncode, 0)
            self.assertEqual(self.checks_events(), [], extra)

    def test_exit_that_is_not_the_integer_0_is_not_reused(self):
        self.hook()
        [event] = self.checks_events()
        for value in (False, 0.0, "0"):
            (self.job_dir(JOB) / "events.jsonl").write_text(json.dumps({**event, "exit": value}) + "\n")
            before = self.runs()
            self.gate(JOB)
            self.assertEqual(self.runs(), before + 1, value)

    def test_unreadable_line_before_a_pass_still_reuses(self):
        self.hook()
        path = self.job_dir(JOB) / "events.jsonl"
        path.write_bytes(b'{"kind": "checks", garbled\nnot utf-8 \xff\n' + path.read_bytes())
        self.assertEqual(self.gate(JOB).returncode, 0)
        self.assertEqual(self.runs(), 1)

    def test_missing_final_newline_is_restored_before_appending(self):
        path = self.job_dir(JOB) / "events.jsonl"
        path.write_text('{"kind": "advance", "round": 1}')
        self.hook()
        lines = [json.loads(l) for l in path.read_text().splitlines()]
        self.assertEqual([e["kind"] for e in lines], ["advance", "checks"])

    def test_unwritable_events_still_gives_the_verdict(self):
        path = self.job_dir(JOB) / "events.jsonl"
        path.write_text("")
        path.chmod(0o444)
        self.fake_checks(1)
        first = self.hook()
        self.assertEqual(first.returncode, 2)
        self.assertIn("factory/checks.sh fails", first.stderr)
        self.assertIn("not recorded", first.stderr)
        res = self.gate(JOB)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertTrue(self.checks_md().startswith("GATE: FAIL\n"))
        self.assertIn("not recorded", res.stderr)

    def test_stop_hook_active_says_when_the_run_is_not_recorded(self):
        self.write_job(JOB, stage="build", round=1, branch="test/issue-1-x", worktree=str(self.tmp / "missing"))
        res = self.hook(stop_hook_active=True)
        self.assertEqual(res.returncode, 0)
        self.assertIn("not recorded", res.stderr)

    def test_reused_checks_md_names_the_sha(self):
        self.hook()
        self.gate(JOB)
        md = self.checks_md()
        self.assertIn(f"## checks.sh\nchecks.sh was not run again: a PASS was recorded for commit {self.head()} by the hook", md)
        summary = md.split("## Summary\n")[1].split("\n\n")[0]
        self.assertIn("checks.sh was not run again", summary)
        log = (self.job_dir(JOB) / "round-1" / "checks.log").read_text()
        self.assertIn(self.head(), log)
        self.assertEqual(len(log.splitlines()), 1)
