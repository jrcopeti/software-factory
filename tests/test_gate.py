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
