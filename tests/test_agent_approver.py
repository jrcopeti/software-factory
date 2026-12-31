"""Files escalate only from `escalate_paths`: the approver prompt and the profiles name none of their own."""

import json
import re
import unittest
from pathlib import Path

from tests import prompt_text

ROOT = Path(__file__).resolve().parent.parent
HEADING = "## Approver escalations"
NAMES = ("README", "AGENTS.md", "GLOSSARY", "ADR", "threat model", "public prose")


def approver_problems(text):
    """What in the approver prompt names files to escalate or drops a rule it must keep."""
    problems = [f"names {word}" for word in ("public prose", "workflow", ".github") if word in text]
    if re.search(r"\bCI\b", text):
        problems.append("names CI")
    problems += [f"lacks {word}" for word in ("affecting the pipeline", "escalate_paths") if word not in text]
    return problems


def section(text):
    """The text from the Approver escalations heading to the next ## heading, or None."""
    start = text.find(f"\n{HEADING}\n")
    if start < 0:
        return None
    rest = text[start + 1:]
    end = rest.find("\n## ", len(HEADING))
    return rest if end < 0 else rest[:end]


def profile_problems(text):
    """What in a profile's Approver escalations section is missing or names a doc or folder."""
    body = section(text)
    if body is None:
        return [f"lacks {HEADING}"]
    problems = [] if "escalate_paths" in body else ["lacks escalate_paths"]
    for token in re.findall(r"`([^`]+)`", body):
        if token != "factory/config.json" and ("/" in token or token.endswith(".md")):
            problems.append(f"names {token}")
    problems += [f"names {name}" for name in NAMES if name in body]
    return problems


def config_problems(config):
    """What templates/config.json lacks on its two path lists."""
    want = [("protected_paths", ".github/*"), ("escalate_paths", ".github/*"), ("escalate_paths", "AGENTS.md")]
    return [f"{entry} not in {key}" for key, entry in want if entry not in config.get(key, [])]


OLD_APPROVER = """- changes CI or anything affecting the pipeline;
- adds or edits public prose: the owner approves each doc in its PR;
- changes any file matching `escalate_paths` in `factory/config.json`;
"""
PROSE_SECTION = f"""# Project profile

{HEADING}

Escalate on `escalate_paths` matches, and when the change:

- adds or edits public prose (README, AGENTS.md, threat model, ADRs, GLOSSARY).
"""
FOLDER_SECTION = f"""{HEADING}

Escalate on `escalate_paths` matches, and on a change to a stage in `factory/lib/`.

## Next
"""


class ShippedFilesTest(unittest.TestCase):
    def test_approver_names_no_files_of_its_own(self):
        self.assertEqual([], approver_problems((ROOT / ".claude/agents/approver.md").read_text()))

    def test_approver_asks_for_no_plan_row_or_devlog_entry(self):
        text = (ROOT / ".claude/agents/approver.md").read_text()
        for old in ("PLAN.md", "DEVLOG", "epic step"):
            self.assertNotIn(old, text)

    def test_profiles_name_no_files_of_their_own(self):
        for rel in ("factory/project.md", "templates/project.md"):
            self.assertEqual([], profile_problems((ROOT / rel).read_text()), rel)

    def test_template_config_lists_ci_and_agents_md(self):
        self.assertEqual([], config_problems(json.loads((ROOT / "templates/config.json").read_text())))


class RoundLimitTest(unittest.TestCase):
    """What the approver does when the job has no round left and a review says CHANGES."""

    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / ".claude/agents/approver.md").read_text()
        cls.limit = prompt_text.flat(prompt_text.section(cls.text, "## At the round limit"))

    def test_it_always_escalates(self):
        self.assertIn("When your prompt says `Round limit reached with CHANGES from: <reviewers>.`, always write "
                      "`ESCALATE`, also when the prompt asks you to rewrite the decision.", self.limit)

    def test_it_names_each_reviewer_and_its_rounds(self):
        self.assertIn("Read the reviews in all the `round-*/` folders and the Log in `build.md`. Then, under "
                      "`## For the human`:", self.limit)
        self.assertIn("Name each reviewer still at CHANGES, with every round in which that reviewer asked for changes.",
                      self.limit)

    def test_it_says_whether_an_earlier_fix_caused_each_finding(self):
        self.assertIn("each finding of the final round's `VERDICT: CHANGES` reviews", self.limit)
        self.assertIn("say whether the fix for an earlier round's finding caused it", self.limit)

    def test_it_proposes_a_cut_and_never_decides(self):
        self.assertIn("When one reviewer's findings follow from each other over two rounds or more, name the part of "
                      "the change they are all about. Check with `git grep` whether anything calls it", self.limit)
        self.assertIn("propose what could be removed from the scope", self.limit)
        self.assertIn("You propose and never decide", self.limit)
        self.assertIn("The owner answers with `job feedback`, merges the PR or rejects the job.", self.limit)

    def test_the_description_covers_a_round_with_changes(self):
        self.assertNotIn("all PASS", self.text)


class OldTextsAreFlaggedTest(unittest.TestCase):
    def test_old_approver_bullets(self):
        problems = approver_problems(OLD_APPROVER)
        self.assertIn("names public prose", problems)
        self.assertIn("names CI", problems)

    def test_approver_without_the_rules(self):
        problems = approver_problems("- changes a `.github` workflow;\n")
        self.assertIn("names workflow", problems)
        self.assertIn("names .github", problems)
        self.assertIn("lacks affecting the pipeline", problems)
        self.assertIn("lacks escalate_paths", problems)

    def test_section_with_the_prose_bullet(self):
        problems = profile_problems(PROSE_SECTION)
        for name in NAMES:
            self.assertIn(f"names {name}", problems)

    def test_section_naming_a_folder(self):
        self.assertEqual(["names factory/lib/"], profile_problems("# Profile\n\n" + FOLDER_SECTION))

    def test_missing_section_or_key(self):
        self.assertEqual([f"lacks {HEADING}"], profile_problems("# Profile\n\n## UI\n\nTokens.\n"))
        self.assertEqual(["lacks escalate_paths"], profile_problems(f"# Profile\n\n{HEADING}\n\nMoney.\n"))

    def test_section_stops_at_the_next_heading(self):
        text = f"# Profile\n\n{HEADING}\n\nUse `escalate_paths`.\n\n## Dashboard fixtures\n\n`tests/fixtures/`\n"
        self.assertEqual([], profile_problems(text))

    def test_old_template_config(self):
        config = {"protected_paths": ["factory/checks.sh"], "escalate_paths": [".claude/*"]}
        self.assertEqual(3, len(config_problems(config)))
        self.assertEqual(2, len(config_problems({"protected_paths": [".github/*"]})))


if __name__ == "__main__":
    unittest.main()
