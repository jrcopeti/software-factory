"""Tests of `bullets` in smoke/reports.py on the fixture files in smoke/fixtures/bullets/."""

import unittest
from pathlib import Path

from smoke.reports import bullets

FIXTURES = Path(__file__).parent / "fixtures" / "bullets"

EXPECTED = {
    "doc-01.txt": ["apple"],
    "doc-02.txt": ["first", "second", "third"],
    "doc-03.txt": ["padded", "plain"],
    "doc-04.txt": ["real"],
    "doc-05.txt": ["kept"],
    "doc-06.txt": [],
    "doc-07.txt": [],
    "doc-08.txt": ["alpha", "beta"],
    "doc-09.txt": ["top", "still in"],
    "doc-10.txt": ["outside"],
}


class FixtureBulletsTest(unittest.TestCase):
    def test_table_names_every_fixture(self):
        self.assertEqual(set(EXPECTED), {path.name for path in FIXTURES.glob("*.txt")})

    def test_items_of_each_fixture(self):
        for name, expected in EXPECTED.items():
            with self.subTest(name=name):
                self.assertEqual(bullets((FIXTURES / name).read_text(), "Items"), expected)

    def test_limit_one_gives_first_item(self):
        self.assertEqual(bullets((FIXTURES / "doc-02.txt").read_text(), "Items", limit=1), ["first"])

    def test_limit_zero_gives_empty_list(self):
        self.assertEqual(bullets((FIXTURES / "doc-02.txt").read_text(), "Items", limit=0), [])


if __name__ == "__main__":
    unittest.main()
