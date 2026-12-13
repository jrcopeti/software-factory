"""preflight no longer names the verify-in-browser skill, even for a frontend project."""

import sys
import unittest

from tests.harness import Env


class SkillsTest(Env):
    def test_frontend_project_is_not_asked_for_verify_in_browser(self):
        self.set_config(frontend=True)
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        for line in (r.stdout + r.stderr).splitlines():
            self.assertNotIn("verify-in-browser", line)


if __name__ == "__main__":
    unittest.main()
