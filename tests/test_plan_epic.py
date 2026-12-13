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
        body = text.split("\n---\n", 1)[1]
        steps = {
            m.group(1): m.group(2)
            for m in re.finditer(r"(?ms)^(\d)\. (.*?)(?=^\d\. |^Then tell|\Z)", body)
        }
        self.assertEqual(sorted(steps), [str(n) for n in range(9)])
        self.assertIn("factory/bin/preflight --planning", steps["0"])
        for skill in ("mattpocock-skills:grilling", "mattpocock-skills:domain-modeling"):
            self.assertRegex(steps["1"], r"(?s)Skill tool.{0,80}" + skill)
        for number in ("1", "6", "8"):
            self.assertIn("**Ask**", steps[number])
        self.assertIn("Never merge yourself", steps["7"])
        self.assertRegex(steps["3"], r"(?s)code-review.{0,60}--max-findings all")
        self.assertIn("MERGED", steps["7"])
        self.assertIn("sync-issues.py docs/<topic>/PLAN.md --no-factory", steps["8"])
        self.assertIn("--yes", steps["8"])
        for number in "01234567":
            self.assertNotIn("--yes", steps[number])

if __name__ == "__main__":
    unittest.main()
