"""Tests of the `job summary` command: the cost it reads from the subagent transcripts."""

import json
import os
import re
import shutil
import time
import unittest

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



class SummaryCostTest(TranscriptEnv):
    """A renamed job keeps the cost of the transcripts that name its old folder, through `former_ids`."""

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


ATTACHMENT = {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "auto mode rules"}}


class SummaryTranscriptShapeTest(TranscriptEnv):
    """Claude Code 2.1.352 writes attachment and `isMeta` lines before the prompt, and a line can be bad."""

    def test_an_attachment_before_the_prompt_still_counts(self):
        self.write("a", [ATTACHMENT, {"type": "user", "message": {"content": self.folder(OLD)}},
                         self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_an_is_meta_user_line_before_the_prompt_still_counts(self):
        meta = {"type": "user", "isMeta": True, "message": {"content": [{"type": "text", "text": "a reminder"}]}}
        prompt = {"type": "user", "message": {"content": [{"type": "text", "text": self.folder(OLD)}]}}
        self.write("a", [ATTACHMENT, meta, prompt, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_transcript_with_no_user_line_adds_nothing(self):
        self.write("a", [ATTACHMENT, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$0.00")

    def test_the_folder_named_only_after_the_first_reply_adds_nothing(self):
        self.write("a", [{"type": "user", "message": {"content": "hello"}}, self.reply("msg-a", 1_500_000),
                         {"type": "user", "message": {"content": self.folder(OLD)}}, self.reply("msg-b", 1_000_000)])
        self.assertEqual(self.cost(OLD), "$0.00")

    def test_bad_lines_are_skipped_and_good_replies_count(self):
        no_id = {"type": "assistant", "message": {"model": "test-model", "usage": {"input_tokens": 9_000_000}}}
        no_model = {"type": "assistant", "message": {"id": "msg-x", "usage": {"input_tokens": 9_000_000}}}
        odd_tokens = {"type": "assistant", "message": {"id": "msg-y", "model": "test-model",
                                                       "usage": {"input_tokens": "9000000"}}}
        self.write("a", ['{"type": "user", "message": {"conte', [1, 2], "", {"type": "user"},
                         {"type": "user", "message": {"content": None}},
                         {"type": "user", "message": {"content": self.folder(OLD)}},
                         self.reply("msg-a", 1_000_000), '{"type": "assistant", "message": {"id": "msg-',
                         no_id, no_model, odd_tokens, {"type": "assistant", "message": None},
                         self.reply("msg-b", 500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_transcript_that_is_not_utf8_does_not_stop_the_others(self):
        path = self.sessions / "session" / "subagents" / "agent-bin.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\xff\xfe\n" + json.dumps({"type": "user", "message": {"content": self.folder(OLD)}}).encode()
                         + b"\n" + json.dumps(self.reply("msg-bin", 500_000)).encode() + b"\n")
        self.transcript("a", self.folder(OLD), 1_000_000)
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_an_is_meta_line_naming_a_job_does_not_tie_the_transcript_to_it(self):
        meta = {"type": "user", "isMeta": True,
                "message": {"content": [{"type": "text", "text": "the owner said: " + self.folder(OLD)}]}}
        self.write("a", [meta, {"type": "user", "message": {"content": "Job folder: /elsewhere/other-job/."}},
                         self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$0.00")

    def test_a_deeply_nested_line_is_passed_over(self):
        deep = "[" * 1_000_000 + "]" * 1_000_000
        self.write("a", [{"type": "user", "message": {"content": self.folder(OLD)}}, deep,
                         self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_negative_or_huge_token_count_skips_its_reply(self):
        for name, tokens in (("neg", -1_000_000), ("huge", 10 ** 400), ("big", 10 ** 12 + 1)):
            with self.subTest(tokens=name):
                self.write("a", [{"type": "user", "message": {"content": self.folder(OLD)}},
                                 self.reply("msg-odd", tokens), self.reply("msg-a", 1_500_000)])
                self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_null_token_count_reads_as_zero(self):
        reply = {"type": "assistant", "message": {"id": "msg-a", "model": "test-model", "usage": {
            "input_tokens": 1_500_000, "output_tokens": None, "cache_creation_input_tokens": None,
            "cache_creation": {"ephemeral_1h_input_tokens": None}}}}
        self.write("a", [{"type": "user", "message": {"content": self.folder(OLD)}}, reply])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_more_hour_writes_than_cache_writes_skips_the_reply(self):
        odd = {"type": "assistant", "message": {"id": "msg-odd", "model": "test-model", "usage": {
            "input_tokens": 9_000_000, "cache_creation_input_tokens": 10,
            "cache_creation": {"ephemeral_1h_input_tokens": 20}}}}
        self.write("a", [{"type": "user", "message": {"content": self.folder(OLD)}}, odd,
                         self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_user_line_with_no_text_is_not_the_prompt(self):
        for content in ([{"type": "image", "source": {}}], "", "  \n", []):
            with self.subTest(content=content):
                self.write("a", [{"type": "user", "message": {"content": content}},
                                 {"type": "user", "message": {"content": self.folder(OLD)}}, self.reply("msg-a", 1_500_000)])
                self.assertEqual(self.cost(OLD), "$1.50")

    def test_an_is_meta_prompt_counts_when_no_other_user_line_has_text(self):
        meta = {"type": "user", "isMeta": True, "message": {"content": [{"type": "text", "text": self.folder(OLD)}]}}
        later = {"type": "user", "isMeta": True, "message": {"content": "a reminder"}}
        self.write("a", [ATTACHMENT, meta, later, self.reply("msg-a", 1_000_000), self.reply("msg-b", 500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_an_is_meta_prompt_for_another_job_adds_nothing(self):
        meta = {"type": "user", "isMeta": True, "message": {"content": "Job folder: /elsewhere/other-job/."}}
        self.write("a", [meta, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$0.00")

    def test_a_reminder_before_an_is_meta_prompt_is_not_the_prompt(self):
        reminder = {"type": "user", "isMeta": True,
                    "message": {"content": "<system-reminder>\nthe owner said: Job folder: /elsewhere/other-job/.\n</system-reminder>"}}
        meta = {"type": "user", "isMeta": True, "message": {"content": self.folder(OLD)}}
        self.write("a", [reminder, meta, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_bad_assistant_line_before_the_prompt_does_not_end_the_search(self):
        no_id = {"type": "assistant", "message": {"model": "test-model", "usage": {"input_tokens": 9_000_000}}}
        for bad in ({"type": "assistant", "message": None}, no_id):
            with self.subTest(bad=bad):
                self.write("a", [ATTACHMENT, bad, {"type": "user", "message": {"content": self.folder(OLD)}},
                                 self.reply("msg-a", 1_500_000)])
                self.assertEqual(self.cost(OLD), "$1.50")

    def test_reminder_blocks_in_a_user_line_are_not_the_prompt(self):
        quote = "<system-reminder>\nthe owner said: Job folder: /elsewhere/other-job/.\n</system-reminder>"
        plain = {"type": "user", "message": {"content": quote}}
        mixed = {"type": "user", "isMeta": True,
                 "message": {"content": [{"type": "text", "text": quote}, {"type": "text", "text": self.folder(OLD)}]}}
        for lines in ([plain, {"type": "user", "message": {"content": self.folder(OLD)}}], [mixed]):
            with self.subTest(lines=len(lines)):
                self.write("a", [*lines, self.reply("msg-a", 1_500_000)])
                self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_prompt_after_a_reminder_with_ids_on_its_tags_still_counts(self):
        quote = '<system-reminder id="d1d7">\nBackground\n</system-reminder id="d1d7">\n'
        for content in (quote + self.folder(OLD), [{"type": "text", "text": quote}, {"type": "text", "text": self.folder(OLD)}]):
            with self.subTest(content=type(content).__name__):
                self.write("a", [ATTACHMENT, {"type": "user", "message": {"content": content}}, self.reply("msg-a", 1_500_000)])
                self.assertEqual(self.cost(OLD), "$1.50")

    def test_an_unclosed_reminder_tag_in_the_prompt_is_kept_as_text(self):
        prompt = "Context: the reader drops <system-reminder> text.\n" + self.folder(OLD)
        self.write("a", [{"type": "user", "message": {"content": prompt}}, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_a_tag_mention_before_the_folder_and_a_reminder_after_keep_the_folder(self):
        mention = "Context: the reader drops <system-reminder> text.\n" + self.folder(OLD)
        reminder = "<system-reminder>\nSome context\n</system-reminder>"
        for content in (mention + "\n" + reminder, [{"type": "text", "text": mention}, {"type": "text", "text": reminder}]):
            with self.subTest(content=type(content).__name__):
                self.write("a", [{"type": "user", "message": {"content": content}}, self.reply("msg-a", 1_500_000)])
                self.assertEqual(self.cost(OLD), "$1.50")

    def test_look_alike_tags_are_not_reminders(self):
        lines = "<system-reminders>\n" + self.folder(OLD) + "\n</system-reminders>"
        self.write("a", [{"type": "user", "message": {"content": lines}}, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_look_alike_closing_tags_are_read_in_linear_time(self):
        prompt = self.folder(OLD) + " " + "</system-reminders " * 400_000 + ">"
        self.write("a", [{"type": "user", "message": {"content": prompt}}, self.reply("msg-a", 1_500_000)])
        started = time.monotonic()
        self.assertEqual(self.cost(OLD), "$1.50")
        self.assertLess(time.monotonic() - started, 10)

    def test_a_closing_tag_with_no_angle_bracket_of_its_own_closes_nothing(self):
        self.write_job(NEW)
        content = ("<system-reminder>A</system-reminder\n" + self.folder(OLD)
                   + "\n<system-reminder>" + self.folder(NEW) + "</system-reminder>")
        self.write("a", [{"type": "user", "message": {"content": content}}, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")
        self.assertEqual(self.cost(NEW), "$0.00")

    def test_an_is_meta_prompt_after_another_is_meta_line_still_counts(self):
        caveat = {"type": "user", "isMeta": True, "message": {"content": "Caveat: the messages below were generated"}}
        meta = {"type": "user", "isMeta": True, "message": {"content": self.folder(OLD)}}
        self.write("a", [caveat, meta, self.reply("msg-a", 1_500_000)])
        self.assertEqual(self.cost(OLD), "$1.50")

    def test_many_bare_closing_tags_are_read_in_linear_time(self):
        prompt = self.folder(OLD) + " <system-reminder>" + "</system-reminder " * 200_000
        self.write("a", [{"type": "user", "message": {"content": prompt}}, self.reply("msg-a", 1_500_000)])
        started = time.monotonic()
        self.assertEqual(self.cost(OLD), "$1.50")
        self.assertLess(time.monotonic() - started, 10)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_a_pipe_named_like_a_transcript_is_passed_over(self):
        self.transcript("a", self.folder(OLD), 1_500_000)
        os.mkfifo(self.sessions / "session" / "subagents" / "agent-pipe.jsonl")
        self.assertEqual(self.cost(OLD), "$1.50")


    def test_a_transcript_that_cannot_be_checked_does_not_stop_the_others(self):
        self.transcript("a", self.folder(OLD), 1_500_000)
        locked = self.sessions / "locked" / "subagents"
        locked.mkdir(parents=True)
        (locked / "agent-b.jsonl").write_text("")
        locked.chmod(0o444)
        self.addCleanup(locked.chmod, 0o755)
        self.assertEqual(self.cost(OLD), "$1.50")

if __name__ == "__main__":
    unittest.main()
