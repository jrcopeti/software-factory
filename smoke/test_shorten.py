"""Tests of `shorten` in smoke/shorten.py."""

import unittest

from smoke.shorten import shorten


class ShortenTest(unittest.TestCase):
    def test_fewer_words_than_the_limit_is_unchanged(self):
        self.assertEqual(shorten("the quick", 3), "the quick")

    def test_exactly_the_limit_is_unchanged(self):
        self.assertEqual(shorten("the quick brown", 3), "the quick brown")

    def test_an_unchanged_text_keeps_all_its_whitespace(self):
        self.assertEqual(shorten("  a \t b\n\n", 2), "  a \t b\n\n")

    def test_empty_text_is_unchanged(self):
        self.assertEqual(shorten("", 1), "")

    def test_all_whitespace_is_unchanged(self):
        self.assertEqual(shorten(" \t\n  ", 1), " \t\n  ")

    def test_a_cut_text_ends_in_the_count_of_words_left_out(self):
        self.assertEqual(shorten("the quick brown fox", 2), "the quick [+2 words]")

    def test_one_word_left_out_is_singular(self):
        self.assertEqual(shorten("the quick brown fox", 3), "the quick brown [+1 word]")

    def test_a_limit_of_one_keeps_the_first_word(self):
        self.assertEqual(shorten("the quick brown fox", 1), "the [+3 words]")

    def test_a_cut_text_keeps_the_whitespace_up_to_the_last_kept_word(self):
        self.assertEqual(shorten("  a \t b\n\nc \t\nd e ", 3), "  a \t b\n\nc [+2 words]")

    def test_punctuation_counts_as_a_word(self):
        self.assertEqual(shorten("a -- b c", 2), "a -- [+2 words]")

    def test_an_apostrophe_or_hyphen_does_not_split_a_word(self):
        self.assertEqual(shorten("don't use well-known names", 3), "don't use well-known [+1 word]")

    def test_a_limit_of_zero_raises(self):
        with self.assertRaises(ValueError):
            shorten("the quick", 0)

    def test_a_negative_limit_raises(self):
        with self.assertRaises(ValueError):
            shorten("the quick", -1)

    def test_a_limit_of_zero_raises_for_an_empty_text(self):
        with self.assertRaises(ValueError):
            shorten("", 0)


if __name__ == "__main__":
    unittest.main()
