"""docs/agents.md names every agent, skill, `job` subcommand, job-folder file and model key, read from the sources."""

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "agents.md"
SKILL = ROOT / ".claude" / "skills" / "factory" / "SKILL.md"
JOB_DIR = "<repo>/factory/jobs/<job-id>/"
SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")


def agents():
    """`.claude/agents/<file>.md` for each agent file."""
    return sorted(f".claude/agents/{p.name}" for p in (ROOT / ".claude" / "agents").glob("*.md"))


def skills():
    """The folder names in .claude/skills/."""
    return sorted(p.name for p in (ROOT / ".claude" / "skills").iterdir() if p.is_dir())


def subcommands():
    """The word after `job ` on each usage line of factory/bin/job's docstring."""
    doc = ast.get_docstring(ast.parse((ROOT / "factory" / "bin" / "job").read_text()))
    return sorted({m[1] for m in re.finditer(r"^  job (\S+)", doc, re.MULTILINE)})


def job_files():
    """The path after <repo>/factory/jobs/<job-id>/ on each line of the factory skill's `## Files` block."""
    section = SKILL.read_text().split("\n## Files\n", 1)[1]
    block = section.split("```\n", 2)[1]
    return [line[len(JOB_DIR):].split()[0] for line in block.splitlines() if line.startswith(JOB_DIR)]


def model_keys():
    """`models.<key>` per key under `models` in factory/config.json, and `<section>.model` per section with one."""
    config = json.loads((ROOT / "factory" / "config.json").read_text())
    keys = [f"models.{k}" for k in config["models"]]
    keys += [f"{name}.model" for name, value in config.items() if isinstance(value, dict) and "model" in value]
    return sorted(keys)


def missing(page):
    """What the page doesn't name, by kind; empty when it names everything."""
    spans = [m[2].strip() for m in SPAN.finditer(page)]
    named = set(spans)
    gaps = {
        "agents": [a for a in agents() if a not in named],
        "skills": [s for s in skills() if s not in named],
        "subcommands": [c for c in subcommands()
                        if not any(s == f"job {c}" or s.startswith(f"job {c} ") for s in spans)],
        "job files": [f for f in job_files() if f not in named],
        "model keys": [k for k in model_keys() if k not in named],
    }
    return {kind: names for kind, names in gaps.items() if names}


def full_page():
    """A page that names every source entry once."""
    names = agents() + skills() + [f"job {c}" for c in subcommands()] + job_files() + model_keys()
    return "\n".join(f"- `{n}`" for n in names) + "\n- `job archive --all`\n"


class AgentsDocTest(unittest.TestCase):
    def test_the_page_misses_nothing(self):
        self.assertEqual({}, missing(PAGE.read_text()))

    def test_each_source_list_is_read(self):
        for read in (agents, skills, subcommands, job_files, model_keys):
            self.assertNotEqual([], read(), read.__name__)
        self.assertIn("archive", subcommands())
        self.assertIn("unarchive", subcommands())

    def test_a_page_with_every_name_misses_nothing(self):
        self.assertEqual({}, missing(full_page()))

    def test_a_removed_agent_is_reported(self):
        agent = agents()[0]
        page = full_page().replace(f"`{agent}`", "")
        self.assertEqual({"agents": [agent]}, missing(page))

    def test_a_removed_skill_is_reported(self):
        page = full_page().replace("`factory`", "")
        self.assertEqual({"skills": ["factory"]}, missing(page))

    def test_a_removed_job_file_is_reported(self):
        page = full_page().replace("`spec.md`", "")
        self.assertEqual({"job files": ["spec.md"]}, missing(page))

    def test_a_removed_model_key_is_reported(self):
        page = full_page().replace("`models.add-step`", "")
        self.assertEqual({"model keys": ["models.add-step"]}, missing(page))

    def test_each_model_key_in_the_config_is_reported_when_removed(self):
        config = json.loads((ROOT / "factory" / "config.json").read_text())
        keys = [f"models.{k}" for k in config["models"]]
        keys += ["conflicts.model", "pr_tour.model", "pr_body.model", "recheck.model"]
        for key in keys:
            with self.subTest(key=key):
                page = full_page().replace(f"`{key}`", "")
                self.assertEqual({"model keys": [key]}, missing(page))

    def test_removed_job_archive_spans_report_archive(self):
        page = re.sub(r"`job archive(?: [^`]*)?`", "", full_page())
        self.assertEqual({"subcommands": ["archive"]}, missing(page))

    def test_a_name_counts_only_as_a_whole_span(self):
        page = full_page().replace("`job unarchive`", "`job unarchived` and job unarchive")
        self.assertEqual({"subcommands": ["unarchive"]}, missing(page))


if __name__ == "__main__":
    unittest.main()
