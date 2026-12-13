"""preflight checks agent-browser only for a frontend project, and the agents name the not-looked-at rule."""

import os
import sys
import unittest

from tests.harness import SOURCE, Env

AGENTS = ["reviewer-ui", "reviewer-ux", "approver"]


class AgentBrowserTest(Env):
    def lines(self):
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        return [x for x in (r.stdout + r.stderr).splitlines() if "agent-browser" in x]

    def test_fails_naming_the_install_commands_when_not_on_path(self):
        self.set_config(frontend=True)
        dirs = [self.tmp / "fakebin"] + [d for d in os.environ["PATH"].split(os.pathsep)
                                          if not os.path.exists(os.path.join(d, "agent-browser"))]
        self.env["PATH"] = os.pathsep.join(str(d) for d in dirs)
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("FAIL"), lines[0])
        self.assertIn("npm install -g agent-browser", lines[0])
        self.assertIn("agent-browser install", lines[0])

    def test_ok_with_agent_browser_on_path(self):
        self.set_config(frontend=True)
        fake = self.tmp / "tool"
        fake.mkdir()
        (fake / "agent-browser").write_text("#!/bin/sh\nexit 0\n")
        (fake / "agent-browser").chmod(0o755)
        self.env["PATH"] = f"{fake}{os.pathsep}{self.env['PATH']}"
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("ok"), lines[0])

    def test_says_nothing_when_frontend_is_false(self):
        self.set_config(frontend=False)
        self.assertEqual(self.lines(), [])

    def test_agents_name_the_not_looked_at_rule(self):
        for name in AGENTS:
            text = (SOURCE / f".claude/agents/{name}.md").read_text()
            self.assertIn("not looked at in a browser", text, name)


if __name__ == "__main__":
    unittest.main()
