import json
import re
import unittest

from tests.harness import SOURCE

SKILL = ".claude/skills/plan-epic/SKILL.md"
SCRIPT = ".claude/skills/plan-epic/scripts/sync-issues.py"


def frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


class PlanEpicSkillTest(unittest.TestCase):
    def test_folder_name_description_and_manifest(self):
        self.assertTrue((SOURCE / SKILL).is_file())
        self.assertTrue((SOURCE / SCRIPT).is_file())
        self.assertFalse((SOURCE / ".claude/skills/planning-epic").exists())
        fields = frontmatter((SOURCE / SKILL).read_text())
        self.assertIsNotNone(fields, "SKILL.md has no frontmatter")
        self.assertEqual(fields.get("name"), "plan-epic")
        description = fields.get("description", "")
        self.assertTrue(description)
        self.assertLess(len(description), 1024)
        self.assertIn("add-step", description)
        files = json.loads((SOURCE / "manifest.json").read_text())["files"]
        self.assertIn(SKILL, files)
        self.assertIn(SCRIPT, files)
        self.assertEqual([f for f in files if "planning-epic" in f], [])

    def test_body_keeps_its_gates(self):
        text = (SOURCE / SKILL).read_text()
        self.assertIn("mattpocock-skills:grilling", text)
        self.assertIn("mattpocock-skills:domain-modeling", text)
        self.assertIn("Skill tool", text)
        self.assertIn("factory/bin/preflight --planning", text)
        self.assertGreaterEqual(text.count("**Ask**"), 3)
        self.assertIn("never merge", text.lower())
        self.assertRegex(text, r"(?s)code-review.{0,60}--max-findings all")
        merged = text.index("MERGED")
        filing = text.index("sync-issues.py docs/<topic>/PLAN.md --no-factory")
        self.assertGreater(filing, merged)
        self.assertIn("--yes", text[filing:])


if __name__ == "__main__":
    unittest.main()
