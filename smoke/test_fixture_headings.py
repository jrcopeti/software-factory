"""Tests of `headings` in smoke/reports.py on the fixtures in smoke/fixtures/headings/."""

import unittest
from pathlib import Path

from smoke.reports import headings

FIXTURES = Path(__file__).parent / "fixtures" / "headings"

EXPECTED = {
    "doc-01.txt": ["Overview"],
    "doc-02.txt": ["Install", "Usage", "Licence"],
    "doc-03.txt": ["Steps"],
    "doc-04.txt": ["After the fence"],
    "doc-05.txt": ["Spaced out  "],
    "doc-06.txt": ["Title ##"],
    "doc-07.txt": [],
    "doc-08.txt": [],
    "doc-09.txt": ["Alpha", "Beta ##", "Gamma "],
    "doc-10.txt": ["Inside"],
}


class FixtureHeadingsTest(unittest.TestCase):
    def test_every_fixture_has_a_table_entry(self):
        self.assertEqual({p.name for p in FIXTURES.glob("*.txt")}, set(EXPECTED))

    def test_headings_of_each_fixture(self):
        for name, expected in EXPECTED.items():
            with self.subTest(name):
                self.assertEqual(headings((FIXTURES / name).read_text()), expected)


if __name__ == "__main__":
    unittest.main()
