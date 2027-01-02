"""read_json, the strict read the `job` commands, the board and the dashboard server use on files others write."""

import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE

sys.path.insert(0, str(SOURCE / "factory"))
from lib.jsonfile import BadJson, read_json


class ReadJsonTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "file.json"

    def read(self, content):
        self.path.write_bytes(content)
        return read_json(self.path)

    def assert_bad(self, content):
        """read_json raises BadJson with a one-line reason, which it returns."""
        with self.assertRaises(BadJson) as caught:
            self.read(content)
        self.assertIsInstance(caught.exception, ValueError)
        reason = str(caught.exception)
        self.assertTrue(reason.strip())
        self.assertEqual(len(reason.splitlines()), 1, reason)
        return reason

    def test_a_good_file_gives_its_value_and_whole_numbers_stay_int(self):
        value = self.read('{"a": [1, -2, 0.5, 1e3, true, null], "b": "é"}'.encode())
        self.assertEqual(value, {"a": [1, -2, 0.5, 1000.0, True, None], "b": "é"})
        self.assertEqual([type(n) for n in value["a"][:4]], [int, int, float, float])

    def test_any_json_type_is_returned(self):
        for content, value in ((b"[1]", [1]), (b'"x"', "x"), (b"7", 7), (b"null", None), (b"false", False)):
            with self.subTest(content=content):
                self.assertEqual(self.read(content), value)

    def test_a_byte_order_mark_is_accepted(self):
        self.assertEqual(self.read(b'\xef\xbb\xbf{"a": 1}'), {"a": 1})

    def test_a_missing_file_is_a_file_not_found_error(self):
        with self.assertRaises(FileNotFoundError):
            read_json(self.path)

    def test_a_path_that_cannot_be_read_is_an_os_error(self):
        with self.assertRaises(OSError):
            read_json(self.path.parent)

    def test_bytes_that_are_not_utf_8_are_bad(self):
        self.assert_bad(b'{"a": "\xff"}')

    def test_text_that_is_not_json_is_bad(self):
        for content in (b"", b"{", b"not json", b'{"a": 1} x'):
            with self.subTest(content=content):
                self.assert_bad(content)

    def test_nan_is_bad(self):
        self.assert_bad(b'{"a": NaN}')

    def test_infinity_is_bad(self):
        self.assert_bad(b'{"a": Infinity}')

    def test_minus_infinity_is_bad(self):
        self.assert_bad(b'{"a": -Infinity}')

    def test_a_decimal_too_large_for_a_float_is_bad(self):
        for content in (b'{"a": 1e999}', b'{"a": -1e999}'):
            with self.subTest(content=content):
                self.assert_bad(content)

    def test_a_whole_number_too_large_for_a_float_is_bad(self):
        for digits in (400, 5000):  # 5000 is also past Python's limit on the digits of an int
            with self.subTest(digits=digits):
                self.assert_bad(b'{"a": ' + b"9" * digits + b"}")

    def test_the_reason_quotes_only_the_first_20_characters_of_a_number(self):
        self.assertEqual(self.assert_bad(b"1234567890" * 40), f"number {'1234567890' * 2} is out of range")

    def test_nesting_too_deep_to_parse_is_bad(self):
        for content in (b"[" * 200000, b'{"a": ' * 200000):
            with self.subTest(content=content[:6]):
                self.assert_bad(content)


if __name__ == "__main__":
    unittest.main()
