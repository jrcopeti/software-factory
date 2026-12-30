"""Tests of `to_roman` in smoke/roman.py."""

import unittest

from smoke.roman import to_roman


class ToRomanTest(unittest.TestCase):
    def test_each_symbol_stands_for_its_value(self):
        symbols = {1: "I", 5: "V", 10: "X", 50: "L", 100: "C", 500: "D", 1000: "M"}
        for number, numeral in symbols.items():
            with self.subTest(number=number):
                self.assertEqual(to_roman(number), numeral)

    def test_fours_and_nines_use_the_short_form(self):
        short_forms = {4: "IV", 9: "IX", 40: "XL", 90: "XC", 400: "CD", 900: "CM"}
        for number, numeral in short_forms.items():
            with self.subTest(number=number):
                self.assertEqual(to_roman(number), numeral)

    def test_a_number_can_combine_several_short_forms(self):
        self.assertEqual(to_roman(1994), "MCMXCIV")

    def test_a_symbol_repeats(self):
        self.assertEqual(to_roman(3), "III")

    def test_the_lowest_number_is_one(self):
        self.assertEqual(to_roman(1), "I")

    def test_the_highest_number_is_3999(self):
        self.assertEqual(to_roman(3999), "MMMCMXCIX")

    def test_zero_raises(self):
        with self.assertRaisesRegex(ValueError, "from 1 to 3999, got 0$"):
            to_roman(0)

    def test_4000_raises(self):
        with self.assertRaisesRegex(ValueError, "from 1 to 3999, got 4000$"):
            to_roman(4000)


if __name__ == "__main__":
    unittest.main()
