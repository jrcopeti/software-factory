import unittest

from tests.harness import SOURCE

SKILL = ".claude/skills/factory/SKILL.md"
NAME = "pr-tour prompt"


class PrTourBlockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (SOURCE / SKILL).read_text()
        start = cls.text.index("**approve.**")
        end = cls.text.index("## Before you start")
        cls.approve = cls.text[start:end]
        a = cls.approve.index("- `APPROVE`")
        e = cls.approve.index("- `ESCALATE`")
        r = cls.approve.index("`advance <id> approved` is refused")
        b = cls.approve.index(f"**{NAME}.**")
        cls.approve_bullet = cls.approve[a:e]
        cls.escalate_bullet = cls.approve[e:r]
        cls.refused = cls.approve[r:b]
        cls.block = cls.approve[b : cls.approve.index("Never merge, even")]

    def test_block_defined_once(self):
        self.assertEqual(self.text.count(f"**{NAME}.**"), 1)
        self.assertEqual(self.text.count("annotate.mjs"), 1)
        self.assertEqual(self.text.count("Call the Skill tool"), 1)

    def test_block_steps(self):
        block = self.block
        for word in (
            "diff",
            "tour-<pr>.notes.json",
            "annotate.mjs",
            "render",
            "whatItDoes",
            "fileNotes",
            "non-empty",
            "factory/jobs/<id>/pr-tour",
            'Call the Skill tool with "pr-tour"',
            "PR: #<pr>",
        ):
            self.assertIn(word, block)
        order = [block.index(w) for w in ("diff", "notes.json", "annotate.mjs", "render", "non-empty")]
        self.assertEqual(order, sorted(order))

    def test_block_reply(self):
        block = self.block
        self.assertIn("path of the HTML page as the first line", block)
        self.assertIn("item count", block)
        self.assertIn("file:line", block)

    def test_places_point_at_block(self):
        for place in (self.approve_bullet, self.escalate_bullet, self.refused):
            self.assertIn(NAME, place)
        self.assertNotIn("Call the Skill tool", self.approve_bullet)
        self.assertNotIn("Call the Skill tool", self.escalate_bullet)
        self.assertNotIn("Call the Skill tool", self.refused)

    def test_threshold_and_first_line(self):
        self.assertIn("pr_tour.when_files_over", self.approve_bullet)
        self.assertIn("pr_tour.when_files_over", self.escalate_bullet)
        self.assertIn("pr_tour.model", self.approve_bullet)
        for place in (self.approve_bullet, self.escalate_bullet):
            self.assertIn("from the first line of its reply", place)


if __name__ == "__main__":
    unittest.main()
