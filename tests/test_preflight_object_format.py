"""preflight fails on a repository that isn't SHA-1, since the fix-pass pin only takes 40-hex shas."""

import sys
import unittest

from tests.harness import Env


class ObjectFormatTest(Env):
    def line(self):
        r = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight", "--offline"])
        lines = [x for x in (r.stdout + r.stderr).splitlines() if "SHA-1" in x]
        self.assertEqual(len(lines), 1, r.stdout + r.stderr)
        return lines[0], r.returncode

    def test_ok_in_a_sha1_repository(self):
        line, _ = self.line()
        self.assertTrue(line.startswith("ok"), line)

    def test_fails_in_a_sha256_repository(self):
        other = self.tmp / "sha256"
        self.git("init", "-q", "--object-format=sha256", str(other))
        self.env["GIT_DIR"] = str(other / ".git")
        line, code = self.line()
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertIn("sha256", line)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
