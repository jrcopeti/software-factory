"""Tests of the prose-writer agent's status words."""

import re
import unittest
from pathlib import Path

from tests.prompt_text import flat


class ProseStatusWordsTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_writer_and_skill_name_ready_and_blocked_not_done(self):
        skill = (self.ROOT / ".claude" / "skills" / "factory" / "SKILL.md").read_text()
        [listing] = [l for l in skill.splitlines() if "/prose.md" in l]
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        for text in (writer, listing):
            self.assertIn("STATUS: READY", text)
            self.assertIn("STATUS: BLOCKED" if text is not listing else "BLOCKED", text)
            self.assertNotIn("STATUS: " + "DONE", text)

    def test_builder_writes_a_docs_brief_and_never_edits_prose(self):
        builder = (self.ROOT / ".claude" / "agents" / "builder.md").read_text()
        self.assertIn('<main checkout>/factory/bin/job brief-add <job-id> <path> "<fact>"', builder)
        self.assertNotIn("## Docs brief addendum", builder)
        self.assertRegex(builder, r"Never create, edit, delete or rename a file that matches `prose_paths`")
        self.assertNotIn("finish with `STATUS: READY` while `checks.sh` fails", builder)
        self.assertIn("never the full `checks.sh`", builder)
        self.assertNotIn("After a gate failure whose output", builder)

    def test_writer_rewrites_a_push_leak_push_refuses_and_names_no_brain_file(self):
        writer = flat((self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text())
        self.assertIn("A push refused with a `leak-push:` line", writer)
        self.assertIn("redo the unpushed commits, so that none of them holds it", writer)
        self.assertIn("without any path or brain file name, since that text is posted", writer)
        self.assertIn("Never use `--no-verify`.", writer)

    def test_writer_never_runs_full_checks_and_blocks_on_an_unsupported_brief_item(self):
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        self.assertNotIn("bash <main checkout>/factory/checks.sh", writer)
        self.assertIn("Never run the full `checks.sh`", writer)
        self.assertRegex(writer, r"can't be supported by either brief, the spec or the code, write\s+`STATUS: BLOCKED`")

    def test_writer_has_a_brief_and_a_fix_mode(self):
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        self.assertIn("Pick the mode from `prose.mode` in `job.json`: `brief` or `fix`.", writer)
        self.assertEqual(re.findall(r"^### (.+) mode$", writer, re.M), ["Brief", "Fix"])

    def test_writer_fixes_stale_claims_in_brief_mode_only(self):
        writer = (self.ROOT / ".claude" / "agents" / "prose-writer.md").read_text()
        body = writer.split("\n---\n", 1)[1]
        brief_mode = body.split("### Brief mode", 1)[1].split("### Fix mode", 1)[0]
        rule = [l for l in brief_mode.splitlines() if "makes false" in l and "even when the brief doesn't name" in l]
        self.assertTrue(rule)
        self.assertEqual(body.count("makes false"), brief_mode.count("makes false"))
        conventions = (self.ROOT / "factory" / "conventions.md").read_text()
        public_prose = conventions.split("## Public prose", 1)[1].split("\n## ", 1)[0]
        self.assertIn("makes false", public_prose)


if __name__ == "__main__":
    unittest.main()
