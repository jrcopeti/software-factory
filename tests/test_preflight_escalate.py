"""preflight warns, and never fails, while `escalate_paths` has no `.github/*` entry."""

import json
import sys
import unittest

from tests.harness import Env


class EscalateWarningTest(Env):
    def lines(self):
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        return [x for x in (r.stdout + r.stderr).splitlines() if "escalate_paths" in x]

    def assert_warns(self):
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("warn "), lines[0])
        self.assertIn(".github/*", lines[0])
        self.assertIn("factory/config.json", lines[0])

    def test_warns_when_the_list_lacks_the_entry(self):
        self.set_config(escalate_paths=[".claude/*", "AGENTS.md"])
        self.assert_warns()

    def test_warns_when_the_key_is_missing(self):
        path = self.repo / "factory" / "config.json"
        config = json.loads(path.read_text())
        config.pop("escalate_paths", None)
        path.write_text(json.dumps(config, indent=2) + "\n")
        self.assert_warns()

    def test_silent_with_the_entry(self):
        self.set_config(escalate_paths=[".claude/*", ".github/*"])
        self.assertEqual(self.lines(), [])

    def test_the_warning_does_not_change_the_exit_code(self):
        preflight = [sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"]
        self.set_config(escalate_paths=[".github/*"])
        with_entry = self.run_cmd(preflight).returncode
        self.set_config(escalate_paths=[])
        self.assertEqual(with_entry, self.run_cmd(preflight).returncode)


if __name__ == "__main__":
    unittest.main()
