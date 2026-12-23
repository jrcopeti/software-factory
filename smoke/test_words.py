"""Tests of `word_count` in smoke/words.py."""

import unittest

from smoke.words import word_count


class WordCountTest(unittest.TestCase):
    def test_one_word(self):
        self.assertEqual(word_count("hello"), 1)

    def test_several_words(self):
        self.assertEqual(word_count("the quick brown fox"), 4)

    def test_runs_of_spaces_tabs_and_newlines_separate_words(self):
        self.assertEqual(word_count(" a  \t b\n\nc \t\n"), 3)

    def test_empty_string_gives_zero(self):
        self.assertEqual(word_count(""), 0)

    def test_all_whitespace_gives_zero(self):
        self.assertEqual(word_count(" \t\n  "), 0)

    def test_punctuation_counts_as_a_word(self):
        self.assertEqual(word_count("a - b"), 3)


if __name__ == "__main__":
    unittest.main()
