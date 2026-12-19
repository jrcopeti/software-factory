"""Tests of `headings` in smoke/reports.py."""

import unittest

from smoke.reports import headings


class HeadingsTest(unittest.TestCase):
    def test_plain_headings_in_order(self):
        self.assertEqual(headings("## One\ntext\n## Two\n\n## Three"), ["One", "Two", "Three"])

    def test_deeper_heading_left_out(self):
        self.assertEqual(headings("## One\n### Sub\n## Two"), ["One", "Two"])

    def test_heading_in_fence_left_out(self):
        text = "## Before\n```\n## Inside\n```\n~~~\n## Tilde\n~~~\n## After"
        self.assertEqual(headings(text), ["Before", "After"])


if __name__ == "__main__":
    unittest.main()
