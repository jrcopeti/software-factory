"""Fail when docs/agents.md leaves out an agent, a skill, a job subcommand or a job-folder file.

Each list is read from the repo: the files in .claude/agents/, the folders in .claude/skills/, the
`cmd == "<name>"` dispatch in factory/bin/job and the job-folder lines of the factory skill's
Files block. A new item fails here until the page names it.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "agents.md"


def agents():
    return [p.stem for p in sorted((ROOT / ".claude" / "agents").glob("*.md"))]


def skills():
    return [p.name for p in sorted((ROOT / ".claude" / "skills").iterdir()) if p.is_dir()]


def job_commands():
    return re.findall(r'cmd == "([\w-]+)"', (ROOT / "factory" / "bin" / "job").read_text())


def job_folder_entries():
    text = (ROOT / ".claude" / "skills" / "factory" / "SKILL.md").read_text()
    block = text.split("## Files", 1)[1].split("```")[1]
    return re.findall(r"factory/jobs/<job-id>/(\S+)", block)


def missing(page, names):
    return [name for name in names if name not in page]


class AgentsDocTest(unittest.TestCase):
    def setUp(self):
        self.page = PAGE.read_text()

    def check(self, label, names):
        self.assertTrue(names, f"no {label} found, so the parser is broken")
        self.assertEqual([], missing(self.page, names), f"docs/agents.md misses these {label}")

    def test_agents_named(self):
        self.check("agents", agents())

    def test_skills_named(self):
        self.check("skills", skills())

    def test_job_commands_named(self):
        self.check("job subcommands", job_commands())

    def test_job_folder_entries_named(self):
        self.check("job-folder entries", job_folder_entries())

    def test_missing_agent_is_reported(self):
        name = agents()[0]
        page = self.page.replace(name, "")
        self.assertIn(name, missing(page, agents()))


if __name__ == "__main__":
    unittest.main()
