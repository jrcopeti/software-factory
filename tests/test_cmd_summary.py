"""Tests of the `job summary` command: the cost it reads from the subagent transcripts."""

import json
import re
import shutil
import unittest

from tests.harness import Env

OLD = "001-add-dark-mode"
NEW = "001-PRW-23-add-dark-mode"
PRICE = {"input": 1.0, "output": 0.0, "cache_write_5m": 0.0, "cache_write_1h": 0.0, "cache_read": 0.0}


class SummaryCostTest(Env):
    """A renamed job keeps the cost of the transcripts that name its old folder, through `former_ids`."""

    def setUp(self):
        super().setUp()
        self.set_config(prices_usd_per_mtok={"test-model": PRICE})
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(OLD)
        self.sessions = self.tmp / "claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.repo))

    def transcript(self, name, prompt, input_tokens):
        """A subagent transcript whose first line is the prompt and whose one reply used input_tokens."""
        path = self.sessions / "session" / "subagents" / f"agent-{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        reply = {"type": "assistant", "message": {"id": f"msg-{name}", "model": "test-model",
                                                   "usage": {"input_tokens": input_tokens}}}
        lines = [{"type": "user", "message": {"content": prompt}}, reply]
        path.write_text("".join(json.dumps(line) + "\n" for line in lines))

    def folder(self, job_id):
        return f"Job folder: {self.job_dir(job_id)}/."

    def cost(self, job_id):
        res = self.job("summary", job_id)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.splitlines()[1].split()[6]

    def rename(self, **fields):
        shutil.move(self.job_dir(OLD), self.job_dir(NEW))
        self.write_job(NEW, **fields)

    def test_a_renamed_job_with_former_ids_keeps_its_cost(self):
        self.transcript("a", self.folder(OLD), 1_500_000)
        before = self.cost(OLD)
        self.assertEqual(before, "$1.50")
        self.rename(former_ids=[OLD])
        self.assertEqual(self.cost(NEW), before)

    def test_a_renamed_job_without_former_ids_costs_nothing(self):
        self.transcript("a", self.folder(OLD), 1_500_000)
        self.rename()
        self.assertEqual(self.cost(NEW), "$0.00")

    def test_a_transcript_naming_both_ids_counts_once(self):
        self.transcript("a", f"{self.folder(OLD)} {self.folder(NEW)}", 1_500_000)
        self.rename(former_ids=[OLD])
        self.assertEqual(self.cost(NEW), "$1.50")


if __name__ == "__main__":
    unittest.main()
