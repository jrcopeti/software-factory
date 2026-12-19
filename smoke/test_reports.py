"""Tests of `headings`, `fields` and `has_section` in smoke/reports.py."""

import tempfile
import unittest
from pathlib import Path

from smoke.reports import fields, has_section, headings


class HeadingsTest(unittest.TestCase):
    def test_plain_headings_in_order(self):
        self.assertEqual(headings("## One\ntext\n## Two\n\n## Three"), ["One", "Two", "Three"])

    def test_deeper_heading_left_out(self):
        self.assertEqual(headings("## One\n### Sub\n## Two"), ["One", "Two"])

    def test_heading_in_fence_left_out(self):
        text = "## Before\n```\n## Inside\n```\n~~~\n## Tilde\n~~~\n## After"
        self.assertEqual(headings(text), ["Before", "After"])


class FieldsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_header_keys_upper_cased_and_sorted(self):
        path = self.dir / "file.md"
        path.write_text("zeta: 1\nAlpha: 2\n\nbody: text\n")
        result = fields(path)
        self.assertEqual(result, {"ALPHA": "2", "ZETA": "1"})
        self.assertEqual(list(result), ["ALPHA", "ZETA"])

    def test_blank_first_line_gives_empty_dict(self):
        path = self.dir / "file.md"
        path.write_text("\nKEY: value\n")
        self.assertEqual(fields(path), {})

    def test_missing_file_gives_empty_dict(self):
        self.assertEqual(fields(self.dir / "missing.md"), {})


class HasSectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_present_section_gives_true(self):
        path = self.dir / "file.md"
        path.write_text("# Title\n\n## Summary\ntext\n## Other\n")
        self.assertTrue(has_section(path, "Summary"))

    def test_absent_section_gives_false(self):
        path = self.dir / "file.md"
        path.write_text("# Title\n\n## Other\ntext\n")
        self.assertFalse(has_section(path, "Summary"))

    def test_missing_file_gives_false(self):
        self.assertFalse(has_section(self.dir / "missing.md", "Summary"))


if __name__ == "__main__":
    unittest.main()
