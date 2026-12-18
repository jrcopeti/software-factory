"""The `conflicts` config block."""

import json
import re
import sys
import unittest

from tests.harness import SOURCE, Env


class ConflictsConfigTest(Env):
    BAD = ({"small_lines": True}, {"small_lines": 0}, {"small_lines": -1}, {"small_lines": 2.5},
           {"small_lines": "20"}, {"model": ""}, {"model": 3}, {"model": "  "}, {"model": "my model"}, {"model": "a=b"}, 5)

    def test_lib_config_holds_the_only_model_name_rule(self):
        config = (SOURCE / "factory" / "lib" / "config.py").read_text()
        self.assertEqual(1, len(re.findall(r'^MODEL_NAME = re\.compile\(r".*?"\)', config, re.M)))
        self.assertNotIn("MODEL_NAME =", (SOURCE / "factory" / "bin" / "preflight").read_text())

    def test_preflight_accepts_model_aliases(self):
        for model in ("sonnet", "claude-opus-5-5[1m]", "opus[1m]"):
            self.set_config(conflicts={"small_lines": 20, "model": model})
            self.assertTrue(self.preflight_line().startswith("ok"), model)

    def test_preflight_refuses_what_the_agent_tool_cannot_take(self):
        for model in ("--x", "-", "[", "a:b", "a@b", "a/b"):
            self.set_config(conflicts={"small_lines": 20, "model": model})
            self.assertTrue(self.preflight_line().startswith("FAIL"), model)

    def test_templates_config_has_the_block(self):
        config = json.loads((SOURCE / "templates" / "config.json").read_text())
        self.assertEqual(config["conflicts"], {"small_lines": 20, "model": "sonnet"})

    def test_job_refuses_a_bad_block(self):
        self.add_issue(2, "Fix the login page")
        for block in self.BAD:
            self.set_config(conflicts=block)
            for args in (("create", "2"), ("queue",)):
                res = self.job(*args)
                self.assertNotEqual(res.returncode, 0, f"{args[0]} accepted {block!r}")
                self.assertIn("conflicts", res.stderr)

    def preflight_line(self):
        res = self.run_cmd([sys.executable, self.repo / "factory" / "bin" / "preflight"])
        return next(l for l in res.stdout.splitlines() if "conflicts" in l)

    def test_preflight_refuses_a_bad_block(self):
        for block in self.BAD:
            self.set_config(conflicts=block)
            self.assertTrue(self.preflight_line().startswith("FAIL"), block)

    def test_missing_or_partial_block_passes(self):
        self.add_issue(2, "Fix the login page")
        for block in (None, {}, {"small_lines": 5}, {"model": "opus"}, {"small_lines": 1, "model": "haiku"}):
            config = json.loads((self.repo / "factory" / "config.json").read_text())
            config.pop("conflicts", None)
            if block is not None:
                config["conflicts"] = block
            (self.repo / "factory" / "config.json").write_text(json.dumps(config))
            self.assertTrue(self.preflight_line().startswith("ok"), block)
            res = self.job("queue")
            self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
