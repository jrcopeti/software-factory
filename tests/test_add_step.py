import json
import re
import unittest

from tests.harness import SOURCE

SKILL = ".claude/skills/add-step/SKILL.md"


def frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


class AddStepSkillTest(unittest.TestCase):
    def test_frontmatter(self):
        fields = frontmatter((SOURCE / SKILL).read_text())
        self.assertIsNotNone(fields, "SKILL.md has no frontmatter")
        self.assertEqual(fields.get("name"), "add-step")
        description = fields.get("description", "")
        self.assertTrue(description)
        self.assertLess(len(description), 1024)

    def test_manifest_lists_skill(self):
        files = json.loads((SOURCE / "manifest.json").read_text())["files"]
        self.assertIn(SKILL, files)


if __name__ == "__main__":
    unittest.main()
