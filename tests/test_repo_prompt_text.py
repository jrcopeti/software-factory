"""tests/prompt_text.py's flat() leaves one space between words and none at either end."""

import unittest

from tests.prompt_text import flat


class FlatTest(unittest.TestCase):
    def test_collapses_whitespace_and_strips_both_ends(self):
        self.assertEqual(flat("  a \n b\t"), "a b")


if __name__ == "__main__":
    unittest.main()
