"""Tests of `slug` in smoke/slugs.py."""

import unittest

from smoke.slugs import slug


class SlugTest(unittest.TestCase):
    def test_plain_words_lowercased_and_joined(self):
        self.assertEqual(slug("Hello World"), "hello-world")

    def test_punctuation_removed(self):
        self.assertEqual(slug("  Hello, World  "), "hello-world")

    def test_underscore_removed(self):
        self.assertEqual(slug("snake_case"), "snakecase")

    def test_runs_of_spaces_tabs_and_hyphens_become_one_hyphen(self):
        self.assertEqual(slug("a \t- b--c"), "a-b-c")

    def test_leading_and_trailing_separators_stripped(self):
        self.assertEqual(slug("-Route 66-"), "route-66")

    def test_digits_kept(self):
        self.assertEqual(slug("Area 51 2026"), "area-51-2026")

    def test_no_letters_or_digits_gives_empty(self):
        self.assertEqual(slug("!!! ---"), "")
        self.assertEqual(slug(""), "")

    def test_non_ascii_letters_removed_not_transliterated(self):
        self.assertEqual(slug("Café"), "caf")


if __name__ == "__main__":
    unittest.main()
