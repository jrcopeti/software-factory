import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE
from tests.prompt_text import flat, section

SKILL = ".claude/skills/add-step/SKILL.md"
SCRIPT = ".claude/skills/add-step/scripts/next-number.py"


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

    def test_frontmatter_is_one_line_per_field(self):
        text = (SOURCE / SKILL).read_text()
        block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
        for line in block.splitlines():
            self.assertRegex(line, r"^[a-z-]+: ", "a frontmatter value runs onto another line")

    def test_skill_names_script_and_one_round_grill(self):
        text = (SOURCE / SKILL).read_text()
        lower = text.lower()
        self.assertIn("next-number.py", text)
        self.assertIn("one round", lower)
        self.assertIn("five to ten questions", lower)
        self.assertIn("recommended answer", lower)
        self.assertIn("never guess", lower)
        self.assertIn("never a second round", lower)
        self.assertNotIn("at most five questions", lower)
        self.assertNotIn("lettered", lower)

    def test_steps_are_self_contained_and_in_order(self):
        text = (SOURCE / SKILL).read_text()
        self.assertNotRegex(text, r"plan-epic\W{0,4}s? steps? \d", "a step sends the agent to plan-epic")
        self.assertNotIn("plan the epic", text)
        self.assertIn("factory/bin/preflight", text)
        steps = re.search(r"## Steps\n(.*?)\n## ", text, re.S).group(1)
        numbers = [int(n) for n in re.findall(r"^(\d+)\. \*\*", steps, re.M)]
        self.assertGreaterEqual(len(numbers), 10, "the steps lost their bold labels")
        self.assertEqual(numbers, list(range(len(numbers))))

    def test_dry_run_comes_before_the_pr_and_the_merge_is_not_polled(self):
        text = (SOURCE / SKILL).read_text()
        steps = re.search(r"## Steps\n(.*?)\n## ", text, re.S).group(1)
        parts = re.split(r"(?m)^\d+\. ", steps)[1:]
        self.assertEqual(len(parts), 11)
        self.assertIn("sync-issues.py docs/<topic>/PLAN.md", parts[7])
        self.assertIn("Don't ask first", parts[8])
        self.assertIn("gh pr create", parts[8])
        self.assertIn("**Ask**", parts[9])
        self.assertIn("Never merge yourself", parts[9])
        self.assertNotIn("**Ask**", parts[10], "the post-merge dry run is a check, not a question")
        for part in parts[:10]:
            self.assertNotIn("--yes", part)
        self.assertIn("--yes", parts[10])
        self.assertNotIn("MERGED", text, "the owner's word is enough that the PR is merged")
        self.assertIn("Write a `|` inside a cell as `\\|`. Never renumber or edit other rows.", text)

    def test_a_step_from_a_recheck_item_names_the_job_and_the_item(self):
        text = " ".join((SOURCE / SKILL).read_text().split())
        self.assertIn("When the step comes from an item of a job's `recheck.md`, make its last task "
                      "`<li>**source**: from recheck of job <job-id>: <the item's title></li>`", text)
        self.assertIn("Cite the title, never the item's number", text)
        self.assertIn("Never put it in the Summary, which has a word limit", text)

    def test_manifest_lists_script(self):
        files = json.loads((SOURCE / "manifest.json").read_text())["files"]
        self.assertIn(SCRIPT, files)


class CloseOutStepTest(unittest.TestCase):
    """add-step records the waiting jobs on its own branch, and says all of it itself."""

    COMMAND = ('"$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/job" close-out --here')

    @classmethod
    def setUpClass(cls):
        cls.text = (SOURCE / SKILL).read_text()
        cls.steps = [flat(part) for part in re.split(r"(?m)^\d+\. ", section(cls.text, "## Steps"))[1:]]
        cls.edit = cls.steps[4]

    def test_the_close_out_runs_between_the_branch_and_the_first_edit(self):
        order = ["git checkout -b docs/<topic>-add-<slug>", "Right after the branch is made, before you write any other file",
                 "From the checkout of that branch, run `factory/bin/job close-out --here`.", self.COMMAND, "next-number.py"]
        places = [self.edit.index(words) for words in order]
        self.assertEqual(places, sorted(places))

    def test_a_linked_worktree_runs_the_main_checkouts_script(self):
        self.assertIn(f"\n   ```bash\n   {self.COMMAND}\n   ```\n", self.text)
        self.assertIn("In a linked worktree, where `git rev-parse --path-format=absolute` gives different paths for "
                      "`--git-dir` and `--git-common-dir`, run the main checkout's script there instead:", self.edit)
        self.assertIn("Job folders exist only in the main checkout, so in a linked worktree the worktree's own "
                      "`factory/bin/job` prints `close-out: nothing to record` while jobs wait.", self.edit)

    def test_a_refused_close_out_stops_the_skill(self):
        for rule in ("On exit 0 go on, whatever lines it printed.",
                     "When it refuses because a close-out pull request is still open, tell the owner to merge or close that "
                     "one first, and stop.",
                     "On any other non-zero exit, show its output and stop.",
                     "`bad arguments` in a linked worktree means that the main checkout is behind the base and its script "
                     "has no `close-out` yet, so ask the owner to pull there."):
            self.assertIn(rule, self.edit)

    def test_its_files_are_staged_committed_and_listed_with_the_plan(self):
        self.assertIn("The command can write the root `CHANGELOG.md`, and `PLAN.md` and `DEVLOG.md` of any epic with a "
                      "recorded job. It commits nothing: those files go in with the plan.", self.steps[4])
        self.assertIn("Stage the plan, the devlog and the files the close-out wrote, then call", self.steps[5])
        self.assertIn("Commit the plan and what the close-out wrote together", self.steps[8])
        self.assertIn("When the close-out recorded jobs, list them in the message too, from its `record` lines.", self.steps[9])

    def test_the_dry_run_comes_after_it(self):
        self.assertNotIn("close-out --here", " ".join(self.steps[5:]))
        self.assertIn("sync-issues.py docs/<topic>/PLAN.md", self.steps[7])

    def test_the_diff_rules_allow_what_it_wrote(self):
        self.assertIn("Done when `git diff <base> --stat` shows only the plan, the devlog and the files the close-out wrote, "
                      "and the plan diff has one new Steps row and no other change of yours", self.edit)
        gotchas = flat(section(self.text, "## Gotchas"))
        self.assertIn("One row and one DEVLOG entry of your own; no renumbering, no other plan edits", gotchas)
        self.assertIn("What the close-out wrote comes on top: leave it as it is.", gotchas)
        self.assertNotIn("shows only the plan and devlog", flat(self.text))


class NextNumberTest(unittest.TestCase):
    def plan(self, *nums, body=None):
        rows = "".join(f"| {n} | **S{n}:** Do it. | it works | todo |\n" for n in nums)
        text = "# Plan\n\n## Steps\n\n| # | Step | Done when | Status |\n| - | - | - | - |\n" + rows
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "PLAN.md"
        path.write_text(body if body is not None else text)
        return path

    def run_script(self, path, *args):
        return subprocess.run([sys.executable, str(SOURCE / SCRIPT), str(path), *args],
                              capture_output=True, text=True)

    def ok(self, path, *args):
        res = self.run_script(path, *args)
        self.assertEqual(res.returncode, 0, res.stderr)
        number, after = res.stdout.splitlines()
        self.assertTrue(number.startswith("number: "))
        self.assertTrue(after.startswith("after: "))
        return number[len("number: "):], after[len("after: "):]

    def refused(self, path, *args):
        res = self.run_script(path, *args)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(res.stdout, "")
        self.assertTrue(res.stderr.startswith("next-number:"), res.stderr)

    def test_extends_whole_after_a_to_i(self):
        plan = self.plan("7", "8", *(f"8{c}" for c in "abcdefghi"), "9")
        self.assertEqual(self.ok(plan, "--extends", "8"), ("8j", "8i"))

    def test_extends_bare_row_places_after_group(self):
        plan = self.plan("4", "4a", "4b", "4c", "4d", "5")
        self.assertEqual(self.ok(plan, "--extends", "4"), ("4e", "4d"))
        self.assertEqual(self.ok(plan, "--extends", "4b"), ("4e", "4d"))

    def test_extends_first_letter(self):
        plan = self.plan("1", "2", "3")
        self.assertEqual(self.ok(plan, "--extends", "2"), ("2a", "2"))

    def test_gaps_are_not_filled(self):
        plan = self.plan("8", "8e", "8g")
        self.assertEqual(self.ok(plan, "--extends", "8"), ("8h", "8g"))

    def test_new_work_compares_numbers(self):
        plan = self.plan("9", "13", "8j")
        self.assertEqual(self.ok(plan), ("14", "8j"))

    def test_extends_at_z_is_refused(self):
        plan = self.plan("8", *(f"8{c}" for c in "abcdefghijklmnopqrstuvwxyz"))
        self.refused(plan, "--extends", "8")

    def test_extends_unknown_step_is_refused(self):
        self.refused(self.plan("1", "2"), "--extends", "7")

    def test_extends_with_number_is_refused(self):
        self.refused(self.plan("1", "2"), "--extends", "1", "20")

    def test_bad_explicit_numbers_are_refused(self):
        plan = self.plan("1", "2")
        for bad in ("08", "8J", "5|x", "20\n", "-->", "8k-->", "", "0"):
            with self.subTest(bad=bad):
                self.refused(plan, bad)

    def test_explicit_unused_number(self):
        plan = self.plan("1", "2", "3")
        self.assertEqual(self.ok(plan, "20"), ("20", "3"))

    def test_explicit_used_number_is_refused(self):
        self.refused(self.plan("1", "2", "2a"), "2a")
        self.refused(self.plan("1", "2"), "2")

    def test_explicit_letter_goes_after_its_group(self):
        plan = self.plan("1", "2", "2a", "2b", "3")
        self.assertEqual(self.ok(plan, "2f"), ("2f", "2b"))

    def test_explicit_letter_without_group_goes_to_end(self):
        plan = self.plan("1", "2")
        self.assertEqual(self.ok(plan, "20a"), ("20a", "2"))

    def test_malformed_tables_are_refused(self):
        head = "| # | Step | Done when | Status |\n| - | - | - | - |\n"
        cases = {
            "no heading": "# Plan\n\n" + head + "| 1 | a | b | todo |\n",
            "too short": "## Steps\n\n" + head,
            "no # column": "## Steps\n\n| N | Step | Done when | Status |\n| - | - | - | - |\n| 1 | a | b | todo |\n",
            "cell count": "## Steps\n\n" + head + "| 1 | a | todo |\n",
            "bad number": "## Steps\n\n" + head + "| 08 | a | b | todo |\n",
        }
        for name, body in cases.items():
            with self.subTest(name):
                self.refused(self.plan(body=body), "--extends", "1")

    def test_bad_usage_and_missing_plan(self):
        plan = self.plan("1")
        self.refused(plan, "1a", "2a")
        res = subprocess.run([sys.executable, str(SOURCE / SCRIPT)], capture_output=True, text=True)
        self.assertNotEqual(res.returncode, 0)
        self.refused(plan.parent / "missing.md")

    def test_script_does_not_write(self):
        plan = self.plan("1", "2")
        before = plan.read_text()
        self.ok(plan)
        self.assertEqual(plan.read_text(), before)

    def test_prefix_table_plan(self):
        rows = "".join(f"| ABC | {n} | S{n} | Step {n} does one thing. | <ol><li>Do it.</li></ol> | <ol><li>it works</li></ol> | todo |\n"
                       for n in ("1", "2"))
        head = "| Prefix | # | Step | Summary | Tasks | Done when | Status |\n|---|---|---|---|---|---|---|\n"
        path = self.plan(body="# Plan\n\n## Steps\n\n" + head + rows)
        self.assertEqual(self.ok(path), ("3", "2"))
        self.assertEqual(self.ok(path, "--extends", "1"), ("1a", "1"))


class SevenColumnHeaderTest(unittest.TestCase):
    def test_header_is_shared(self):
        header = "| Prefix | # | Step | Summary | Tasks | Done when | Status |"
        for rel in ("factory/conventions.md", ".claude/skills/plan-epic/SKILL.md", SKILL):
            self.assertIn(header, (SOURCE / rel).read_text(), rel)


class SharedTailTest(unittest.TestCase):
    """From the review to the filed issues the two planning skills run the same steps, each in its own words for
    one row or a whole table. These sentences are the ones that must not drift apart."""

    SHARED = (
        "--max-findings all",
        "Do this last before the commit, once every fix is in",
        "With no apply flag it files nothing.",
        "A review fix can lengthen a Summary, so run it again after any later edit to the",
        "Don't ask first: the owner asked for this PR by starting the skill",
        "Check that `git branch --show-current` still prints the branch from step",
        "give feedback, or merge it. Stop and wait.",
        "Never merge yourself.",
        "Take their word: don't check with `gh pr view`.",
        "This dry run is a check, not a question for the owner.",
        "with `--yes` right away and report the",
        "no dry run after it",
        "dry-run output in the message, because merging the PR approves every line of it",
        "prints every line the owner saw in step",
        "and prints no other line.",
        "Anything else stops the filing: a non-zero exit, a missing line",
        "Show the owner the output and wait. On their word, start this step again from the pull",
        "`--yes` runs only when the fresh dry run prints what they approved, never on the old checkout.",
        "This is a local check, not a `gh` call.",
        "the PR isn't merged: tell the owner and wait.",
        "and say what it will do.",
        "If `--yes` exits non-zero, show its output and stop",
        "Done when `--yes` exits zero",
        "When `--yes` did not run, say that instead.",
        "Write a `|` inside a cell as `\\|`.",
    )

    def test_both_skills_keep_the_shared_sentences(self):
        for rel in (".claude/skills/plan-epic/SKILL.md", SKILL):
            text = " ".join((SOURCE / rel).read_text().split())
            for sentence in self.SHARED:
                self.assertIn(sentence, text, rel)

    def test_descriptions_say_what_the_body_does(self):
        for rel in (".claude/skills/plan-epic/SKILL.md", SKILL):
            description = frontmatter((SOURCE / rel).read_text())["description"]
            self.assertIn("dry-runs sync-issues.py, opens the plan PR without asking", description, rel)
            self.assertNotIn("on approval", description, rel)
            self.assertIn("after the owner merges", description, rel)
            self.assertNotIn("before the owner merges", description, rel)

    def test_the_review_message_shows_the_dry_run_step(self):
        for rel, step in ((SKILL, 7), (".claude/skills/plan-epic/SKILL.md", 5)):
            text = " ".join((SOURCE / rel).read_text().split())
            self.assertIn(f"Put step {step}'s dry-run output in the message", text, rel)
            self.assertIn(f"Then run step {step}'s dry run again", text, rel)

    def test_plan_epic_change_flow_has_its_own_branch_and_dry_run_check(self):
        text = (SOURCE / ".claude/skills/plan-epic/SKILL.md").read_text()
        section = " ".join(text.split("## When the steps change")[1].split("## Gotchas")[0].split())
        self.assertIn("git checkout -b docs/<topic>-<slug>", section)
        self.assertIn("The branch step 6 checks is this one, not step 1's", section)
        self.assertIn("Step 5's dry run is done here when it exits zero, whatever it prints", section)
        self.assertIn("open or closed", section)
        self.assertIn("never renumber", section)
        self.assertIn("then --yes when it is clean", frontmatter((SOURCE / SKILL).read_text())["description"])


if __name__ == "__main__":
    unittest.main()
