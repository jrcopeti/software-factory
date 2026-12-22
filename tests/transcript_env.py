"""A job with a config price and the writers of its subagent transcripts, for the tests that read their cost."""

import json
import re

from tests.harness import Env

OLD = "001-add-dark-mode"
NEW = "001-PRW-23-add-dark-mode"
PRICE = {"input": 1.0, "output": 0.0, "cache_write_5m": 0.0, "cache_write_1h": 0.0, "cache_read": 0.0}


class TranscriptEnv(Env):
    """A job with a config price and a place for its subagent transcripts."""

    def setUp(self):
        super().setUp()
        self.set_config(prices_usd_per_mtok={"test-model": PRICE})
        self.add_issue(1, "Add dark mode to the app")
        self.write_job(OLD)
        self.sessions = self.tmp / "claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.repo))

    def write(self, name, lines):
        """A subagent transcript of the given lines: dicts are written as JSON, strings as they are."""
        path = self.sessions / "session" / "subagents" / f"agent-{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join((line if isinstance(line, str) else json.dumps(line)) + "\n" for line in lines))

    def reply(self, msg_id, input_tokens):
        return {"type": "assistant", "message": {"id": msg_id, "model": "test-model",
                                                 "usage": {"input_tokens": input_tokens}}}

    def transcript(self, name, prompt, input_tokens):
        """A subagent transcript whose first line is the prompt and whose one reply used input_tokens."""
        self.write(name, [{"type": "user", "message": {"content": prompt}}, self.reply(f"msg-{name}", input_tokens)])

    def folder(self, job_id):
        return f"Job folder: {self.job_dir(job_id)}/."

    def cost(self, job_id):
        res = self.job("summary", job_id)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.splitlines()[1].split()[6]
