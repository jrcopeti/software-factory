"""Tests of the `job sync` command: the cost and token counts it writes to job.json from the transcripts."""

import unittest

from tests.transcript_env import OLD, TranscriptEnv

PRICE = {"input": 1.0, "output": 2.0, "cache_write_5m": 3.0, "cache_write_1h": 4.0, "cache_read": 0.5}


def reply(msg_id, input_tokens, output_tokens, cache_write, write_1h, cache_read):
    usage = {"input_tokens": input_tokens, "output_tokens": output_tokens, "cache_read_input_tokens": cache_read,
             "cache_creation_input_tokens": cache_write, "cache_creation": {"ephemeral_1h_input_tokens": write_1h}}
    return {"type": "assistant", "message": {"id": msg_id, "model": "test-model", "usage": usage}}


class SyncTokensTest(TranscriptEnv):
    """`job sync` sums the four token counts over the replies it prices, each message id once."""

    def setUp(self):
        super().setUp()
        self.set_config(prices_usd_per_mtok={"test-model": PRICE})

    def sync(self):
        res = self.job("sync", OLD)
        self.assertEqual(res.returncode, 0, res.stderr)
        return self.job_state(OLD)

    def test_sync_writes_the_four_counts_and_keeps_the_cost(self):
        first = reply("msg-a", 100_000, 200_000, 300_000, 100_000, 1_000_000)
        self.write("a", [{"type": "user", "message": {"content": self.folder(OLD)}}, first, first,
                         reply("msg-b", 50_000, 10_000, 0, 0, 0)])
        job = self.sync()
        self.assertEqual(job["tokens"], {"input": 150_000, "output": 210_000, "cache_write": 300_000,
                                         "cache_read": 1_000_000})
        # 5-minute writes are the cache writes less the hour writes, each priced at its own rate.
        cost = (150_000 * 1.0 + 210_000 * 2.0 + (300_000 - 100_000) * 3.0 + 100_000 * 4.0 + 1_000_000 * 0.5) / 1e6
        self.assertEqual(job["cost_usd"], round(cost, 2))
        self.assertEqual(job["cost_usd"], 2.07)

    def test_sync_with_no_matching_transcript_writes_zeros(self):
        self.write("a", [{"type": "user", "message": {"content": "Job folder: /elsewhere/other-job/."}},
                         reply("msg-a", 100_000, 200_000, 300_000, 100_000, 1_000_000)])
        job = self.sync()
        self.assertEqual(job["tokens"], {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0})
        self.assertEqual(job["cost_usd"], 0)


if __name__ == "__main__":
    unittest.main()
