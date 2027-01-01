"""The plan-epic skill and its sync-issues script."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.harness import SOURCE, Env
from tests.prompt_text import flat, section

SKILL = ".claude/skills/plan-epic/SKILL.md"
SCRIPT = ".claude/skills/plan-epic/scripts/sync-issues.py"
CONVERT = ".claude/skills/plan-epic/scripts/convert-table.py"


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
        self.assertIn(CONVERT, files)
        self.assertEqual([f for f in files if "planning-epic" in f], [])

    def test_the_close_out_sets_the_status_of_a_factory_step(self):
        text = " ".join((SOURCE / SKILL).read_text().split())
        self.assertIn("`job close-out` sets the step's Status to `done <date> (#<pr>)` after the merge. Don't set it by hand "
                      "for a factory step.", text)
        self.assertNotIn("builder sets the step's Status", text)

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
        for number in ("1", "7"):
            self.assertIn("**Ask**", steps[number])
        self.assertNotIn("**Ask**", steps["8"], "the post-merge dry run is a check, not a question")
        self.assertIn("Never merge yourself", steps["7"])
        self.assertRegex(steps["3"], r"(?s)code-review.{0,60}--max-findings all")
        self.assertIn("sync-issues.py docs/<topic>/PLAN.md", steps["5"])
        self.assertIn("Don't ask first", steps["6"])
        self.assertIn("gh pr create", steps["6"])
        self.assertNotIn("MERGED", body, "the owner's word is enough that the PR is merged")
        self.assertIn("sync-issues.py docs/<topic>/PLAN.md --no-factory", steps["8"])
        self.assertIn("joined by commas with no spaces, as in `--no-factory 6c,6d`", " ".join(steps["8"].split()))
        self.assertIn("--yes", steps["8"])
        for number in "01234567":
            self.assertNotIn("--yes", steps[number])
        self.assertIn("Write a `|` inside a cell as `\\|`", body)
        self.assertIn("never renumber", body)
        self.assertIn("When a step comes from an item of a job's `recheck.md`, make its last task "
                      "`<li>**source**: from recheck of job <job-id>: <the item's title></li>`", " ".join(body.split()))


class CloseOutStepTest(unittest.TestCase):
    """plan-epic records the waiting jobs on its own branch, for a new plan and for a changed one."""

    COMMAND = ('"$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/factory/bin/job" close-out --here')

    @classmethod
    def setUpClass(cls):
        cls.text = (SOURCE / SKILL).read_text()
        cls.steps = [flat(part) for part in re.split(r"(?m)^\d+\. ", section(cls.text, "## Steps"))[1:]]
        cls.grill = cls.steps[1]
        cls.change = flat(section(cls.text, "## When the steps change"))

    def test_the_close_out_runs_between_the_branch_and_the_first_edit(self):
        order = ["git checkout -b docs/<topic>-plan", "Right after the branch is made, before you write any other file",
                 "From the checkout of that branch, run `factory/bin/job close-out --here`.", self.COMMAND, "mattpocock-skills:grilling"]
        places = [self.grill.index(words) for words in order]
        self.assertEqual(places, sorted(places))

    def test_a_linked_worktree_runs_the_main_checkouts_script(self):
        self.assertIn(f"\n   ```bash\n   {self.COMMAND}\n   ```\n", self.text)
        self.assertIn("In a linked worktree, where `git rev-parse --path-format=absolute` gives different paths for "
                      "`--git-dir` and `--git-common-dir`, run the main checkout's script there instead:", self.grill)
        self.assertIn("Job folders exist only in the main checkout, so in a linked worktree the worktree's own "
                      "`factory/bin/job` prints `close-out: nothing to record` while jobs wait.", self.grill)

    def test_a_refused_close_out_stops_the_skill(self):
        for rule in ("On exit 0 go on, whatever lines it printed.",
                     "When it refuses because a close-out pull request is still open, tell the owner to merge or close that "
                     "one first, and stop.",
                     "On any other non-zero exit, show its output and stop.",
                     "`bad arguments` in a linked worktree means that the main checkout is behind the base and its script "
                     "has no `close-out` yet, so ask the owner to pull there."):
            self.assertIn(rule, self.grill)

    def test_its_files_are_staged_committed_and_listed_with_the_plan(self):
        self.assertIn("The command can write the root `CHANGELOG.md`, and `PLAN.md` and `DEVLOG.md` of any epic with a "
                      "recorded job. It commits nothing: those files go in with the plan.", self.steps[1])
        self.assertIn("and the files the close-out wrote, then call", self.steps[3])
        self.assertIn("Commit the plan and what the close-out wrote together", self.steps[6])
        self.assertIn("When the close-out recorded jobs, list them in the message too, from its `record` lines.", self.steps[7])

    def test_the_dry_run_comes_after_it(self):
        self.assertNotIn("close-out --here", " ".join(self.steps[2:]))
        self.assertIn("sync-issues.py docs/<topic>/PLAN.md", self.steps[5])

    def test_changed_steps_run_it_right_after_their_own_branch(self):
        order = ["git checkout -b docs/<topic>-<slug>",
                 "Right after the branch is made, before you write any other file, run `factory/bin/job close-out --here`, or "
                 "in a linked worktree the command step 1 gives, and stop where step 1 says to stop.",
                 "Then change `PLAN.md` and add a DEVLOG entry, and run steps 3 to 8."]
        places = [self.change.index(words) for words in order]
        self.assertEqual(places, sorted(places))

    def test_changed_steps_keep_what_it_wrote(self):
        self.assertIn("Leave the rows, entries and changelog lines the close-out wrote as they are. In your own edits, change "
                      "only the rows the owner named, and never renumber a row", self.change)


PLAN = "docs/topic/PLAN.md"
HEAD = "| Prefix | # | Step | Summary | Tasks | Done when | Status |\n| - | - | - | - | - | - | - |\n"
SUMMARY = "This step changes one small thing in the factory so that a test can check the issue body."


class SyncIssuesTest(Env):
    def setUp(self):
        super().setUp()
        dest = self.repo / SCRIPT
        dest.parent.mkdir(parents=True)
        shutil.copy2(SOURCE / SCRIPT, dest)
        self.steps = []

    def set_plan(self, *steps):
        """steps are (number, name, status) tuples; the plan is committed to the temp repo."""
        self.steps = steps
        self.set_rows(*(("TOP", n, name, SUMMARY, f"Do {name}.", f"{name} works", status) for n, name, status in steps))

    def set_rows(self, *rows, head=HEAD, path=PLAN):
        """rows are tuples of cells; the plan is committed to the temp repo."""
        text = "".join("| " + " | ".join(r) + " |\n" for r in rows)
        plan = self.repo / path
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text("# Plan\n\n## Steps\n\n" + head + text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "plan")

    def body(self, num, name, status):
        return (f"<!-- epic:{PLAN} step:{num} -->\nEpic: {PLAN}, step {num}\n\n"
                f"## Summary\n{SUMMARY}\n\n## Tasks\nDo {name}.\n\n## Done when\n{name} works\n\n## Status\n{status}\n")

    def add_api_issue(self, number, num, name, status, title=None, body=None, labels=("factory",), state="open"):
        self.fixtures.setdefault("api_issues", []).append({
            "number": number, "title": title or f"TOP-{num}-{name}",
            "body": body if body is not None else self.body(num, name, status),
            "state": state, "labels": list(labels)})
        self.save_fixtures()

    def sync(self, *args):
        return self.run_cmd([sys.executable, self.repo / SCRIPT, PLAN, *args])

    def writes(self):
        return [c for c in self.gh_calls() if c[0] == "issue"]

    def assert_no_label_add_or_reopen(self):
        for call in self.gh_calls():
            self.assertNotIn("--add-label", call)
            self.assertNotIn("reopen", call)
            self.assertNotIn("--state", call)

    # ---- create

    def test_label_comes_from_the_config(self):
        labels = json.loads((self.repo / "factory" / "config.json").read_text())["labels"]
        self.set_config(labels={**labels, "queue": "build-me"})
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        self.assertEqual(call[call.index("--label") + 1], "build-me")

    def test_a_label_gh_would_misread_stops(self):
        labels = json.loads((self.repo / "factory" / "config.json").read_text())["labels"]
        self.set_plan(("1", "Alpha", "todo"))
        for bad in ("a,b", " padded ", ""):
            self.set_config(labels={**labels, "queue": bad})
            res = self.sync("--yes")
            self.assertNotEqual(res.returncode, 0, bad)
            self.assertIn("labels.queue", res.stderr)
        self.assertEqual(self.writes(), [])

    def test_missing_config_stops(self):
        (self.repo / "factory" / "config.json").unlink()
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("labels.queue", res.stderr)
        self.assertEqual(self.writes(), [])

    def test_create_missing_step(self):
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("create", res.stdout)
        [call] = self.writes()
        self.assertEqual(call[:2], ["issue", "create"])
        self.assertEqual(call[call.index("--title") + 1], "TOP-1-Alpha")
        self.assertEqual(call[call.index("--body") + 1].split("\n")[0], f"<!-- epic:{PLAN} step:1 -->")
        self.assertEqual(call[call.index("--label") + 1], "factory")

    def test_create_no_factory_has_no_label(self):
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync("--no-factory", "1", "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        self.assertEqual(call[:2], ["issue", "create"])
        self.assertNotIn("--label", call)

    def test_done_step_without_issue_is_skipped(self):
        self.set_plan(("1", "Alpha", "done 2026-01-01 (#9)"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("skip", res.stdout)
        self.assertEqual(self.writes(), [])

    # ---- update

    def test_update_changed_title_and_body(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", title="1 Old name", body=f"<!-- epic:{PLAN} step:1 -->\nstale\n")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        self.assertEqual(call[:3], ["issue", "edit", "7"])
        self.assertEqual(call[call.index("--title") + 1], "TOP-1-Alpha")
        self.assertEqual(call[call.index("--body") + 1], self.body("1", "Alpha", "todo"))
        self.assert_no_label_add_or_reopen()

    def test_update_title_only_and_body_only(self):
        self.set_plan(("1", "Alpha", "todo"), ("2", "Beta", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", title="1 Old name", labels=())
        self.add_api_issue(8, "2", "Beta", "todo", body=f"<!-- epic:{PLAN} step:2 -->\nstale\n", labels=())
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual([c[:3] for c in self.writes()], [["issue", "edit", "7"], ["issue", "edit", "8"]])

    def test_in_sync_makes_no_write_call(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", labels=())
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("in sync: nothing to do", res.stdout)
        self.assertEqual(self.writes(), [])
        self.assert_no_label_add_or_reopen()

    def test_whole_and_lettered_numbers_round_trip(self):
        self.set_plan(("14", "Beta", "todo"), ("8j", "Gamma", "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        calls = self.writes()
        self.assertEqual([c[c.index("--title") + 1] for c in calls], ["TOP-14-Beta", "TOP-8j-Gamma"])
        for call, num in zip(calls, ("14", "8j")):
            self.assertEqual(call[call.index("--body") + 1].split("\n")[0], f"<!-- epic:{PLAN} step:{num} -->")
        self.add_api_issue(7, "14", "Beta", "todo")
        self.add_api_issue(8, "8j", "Gamma", "todo")
        before = len(self.writes())
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("in sync: nothing to do", res.stdout)
        self.assertEqual(len(self.writes()), before)

    # ---- label

    def test_no_factory_removes_label(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo")
        res = self.sync("--no-factory", "1", "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.writes(), [["issue", "edit", "7", "--remove-label", "factory"]])

    def test_no_factory_closed_issue_is_not_edited(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", state="closed")
        res = self.sync("--no-factory", "1", "--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.writes(), [])

    # ---- close

    def test_close_done_step(self):
        self.set_plan(("1", "Alpha", "done 2026-01-01 (#9)"))
        self.add_api_issue(7, "1", "Alpha", "done 2026-01-01 (#9)")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        self.assertEqual(call[:3], ["issue", "close", "7"])
        self.assertTrue(call[call.index("--comment") + 1].startswith("Done:"))

    def test_close_issue_whose_step_was_removed(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", labels=())
        self.add_api_issue(8, "2", "Beta", "todo")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        self.assertEqual(call[:3], ["issue", "close", "8"])
        comment = call[call.index("--comment") + 1]
        self.assertIn("was removed from", comment)
        self.assertIn(PLAN, comment)

    def test_closed_issue_of_removed_step_is_not_closed_again(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", labels=())
        self.add_api_issue(8, "2", "Beta", "todo", labels=(), state="closed")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.writes(), [])

    # ---- reopen: the script warns and never reopens

    def test_closed_issue_of_open_step_warns_and_is_not_reopened(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", labels=(), state="closed")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue(any(l.startswith("warn") for l in res.stdout.splitlines()), res.stdout)
        self.assertEqual(self.writes(), [])
        self.assert_no_label_add_or_reopen()

    def test_matching_closed_issue_makes_no_write_call(self):
        status = "done 2026-01-01 (#9)"
        self.set_plan(("1", "Alpha", status))
        self.add_api_issue(7, "1", "Alpha", status, labels=(), state="closed")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.writes(), [])

    # ---- dry run

    def test_dry_run_only_reads(self):
        self.set_plan(("1", "Alpha", "todo"), ("2", "Beta", "todo"))
        res = self.sync()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("create  step 1", res.stdout)
        self.assertIn("create  step 2", res.stdout)
        self.assertIn("dry run: 2 change(s)", res.stdout)
        calls = self.gh_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:2], ["api", "--paginate"])
        self.assertEqual(self.writes(), [])

    def test_yes_makes_the_write_calls(self):
        self.set_plan(("1", "Alpha", "todo"), ("2", "Beta", "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("dry run", res.stdout)
        self.assertEqual([c[:2] for c in self.writes()], [["issue", "create"], ["issue", "create"]])

    # ---- errors

    def test_two_issues_for_one_step_is_an_error(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo")
        self.add_api_issue(8, "1", "Alpha", "todo")
        res = self.sync("--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("step 1 has two issues", res.stderr)
        self.assertEqual(self.writes(), [])

    def test_no_factory_unknown_step_is_an_error(self):
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync("--no-factory", "9", "--yes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("--no-factory names steps not in the plan: 9", res.stderr)
        self.assertEqual(self.gh_calls(), [])


    def test_update_line_prints_the_new_title(self):
        self.set_plan(("1", "Alpha", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo", title="1 Alpha")
        res = self.sync()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("update  #7 step 1: TOP-1-Alpha\n", res.stdout)

    # ---- stops

    def assert_stops(self, *needles):
        res = self.sync("--yes")
        self.assertNotEqual(res.returncode, 0)
        for needle in needles:
            self.assertIn(needle, res.stderr)
        self.assertEqual(self.writes(), [])

    def test_a_prefix_that_is_not_three_capitals_stops(self):
        for bad in ("TO", "top", "TOPS", "T0P"):
            with self.subTest(bad=bad):
                self.set_rows((bad, "1", "Alpha", SUMMARY, "Do it.", "it works", "todo"))
                self.assert_stops("three capital letters", repr(bad))

    def test_two_prefixes_in_one_plan_stop(self):
        self.set_rows(("TOP", "1", "Alpha", SUMMARY, "Do it.", "it works", "todo"),
                      ("OTH", "2", "Beta", SUMMARY, "Do it.", "it works", "todo"))
        self.assert_stops("OTH", "TOP", "same prefix")

    def test_a_prefix_another_plan_uses_stops(self):
        self.set_rows(("TOP", "1", "Other", SUMMARY, "Do it.", "it works", "todo"), path="docs/other/PLAN.md")
        self.set_plan(("1", "Alpha", "todo"))
        self.assert_stops("docs/other/PLAN.md", "TOP")

    def test_other_plans_without_a_prefix_column_or_table_are_skipped(self):
        old = "| # | Step | Description | Done when | Status |\n| - | - | - | - | - |\n"
        self.set_rows(("1", "Other", "Do it.", "it works", "todo"), head=old, path="docs/old/PLAN.md")
        (self.repo / "docs/none").mkdir(parents=True)
        (self.repo / "docs/none/PLAN.md").write_text("# Plan\n\nNo steps yet.\n")
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_not_done_column_stops_and_names_the_converter(self):
        old = "| # | Step | Description | Done when | Not done | Status |\n| - | - | - | - | - | - |\n"
        self.set_rows(("1", "Alpha", "Do it.", "it works", "", "todo"), head=old)
        self.assert_stops("not done", "convert-table.py")

    def test_no_prefix_column_stops_and_names_the_converter(self):
        old = "| # | Step | Description | Done when | Status |\n| - | - | - | - | - |\n"
        self.set_rows(("1", "Alpha", "Do it.", "it works", "todo"), head=old)
        self.assert_stops("prefix", "convert-table.py")

    def test_a_description_column_stops_and_names_the_converter(self):
        six = "| Prefix | # | Step | Description | Done when | Status |\n| - | - | - | - | - | - |\n"
        self.set_rows(("TOP", "1", "Alpha", "Do it.", "it works", "todo"), head=six)
        self.assert_stops("'description'", "convert-table.py")

    def test_no_summary_column_stops_and_names_the_converter(self):
        head = "| Prefix | # | Step | Tasks | Done when | Status |\n| - | - | - | - | - | - |\n"
        self.set_rows(("TOP", "1", "Alpha", "Do it.", "it works", "todo"), head=head)
        self.assert_stops("'summary'", "convert-table.py")

    def summary_row(self, summary):
        self.set_rows(("TOP", "4b", "Alpha", summary, "Do it.", "it works", "todo"))

    def test_an_empty_summary_stops(self):
        self.summary_row("")
        self.assert_stops("Summary of step 4b", "empty")

    def test_a_14_word_summary_stops(self):
        self.summary_row(" ".join(["word"] * 14))
        self.assert_stops("Summary of step 4b", "14 words")

    def test_15_and_30_word_summaries_pass(self):
        for n in (15, 30):
            with self.subTest(words=n):
                self.summary_row(" ".join(["word"] * n))
                res = self.sync()
                self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_31_word_summary_stops_and_names_the_step(self):
        self.summary_row(" ".join(["word"] * 31))
        self.assert_stops("Summary of step 4b", "31 words")

    def test_a_summary_with_list_markup_stops(self):
        for tag in ("<ol>", "<li>", "<br>"):
            with self.subTest(tag=tag):
                self.summary_row(" ".join(["word"] * 10) + f" `{tag}` " + " ".join(["word"] * 10))
                self.assert_stops("Summary of step 4b", tag)

    # ---- body

    def test_body_has_the_summary_above_the_tasks(self):
        self.set_plan(("1", "Alpha", "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        body = call[call.index("--body") + 1]
        self.assertTrue(body.startswith(f"<!-- epic:{PLAN} step:1 -->\nEpic: {PLAN}, step 1\n\n## Summary\n"), body)
        self.assertIn(f"## Summary\n{SUMMARY}\n\n## Tasks\n", body)
        self.assertLess(body.index("## Tasks\n"), body.index("## Done when\n"))
        self.assertNotIn("## Description", body)

    def created(self, *row):
        self.set_rows(("TOP", "1", "Alpha", SUMMARY, *row, "todo"))
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        return call[call.index("--title") + 1], call[call.index("--body") + 1]

    def test_title_comes_from_the_step_cell(self):
        for cell in ("Alpha", "**Alpha:**", "Alpha."):
            self.set_rows(("TOP", "1", cell, SUMMARY, "Intro.", "it works", "todo"))
            res = self.sync("--yes")
            self.assertEqual(res.returncode, 0, res.stderr)
            [call] = self.writes()
            self.assertEqual(call[call.index("--title") + 1], "TOP-1-Alpha")
            (self.gh_dir / "calls.jsonl").unlink(missing_ok=True)

    def test_an_ol_cell_with_an_intro_becomes_a_paragraph_and_a_numbered_list(self):
        _, body = self.created("Intro sentence.<ol><li>**a**: do a</li><li>**b**: do b<br>more b</li></ol>",
                               "<ol><li>runs `a \\| b`</li><li>exits 0</li></ol>")
        self.assertTrue(body.startswith(f"<!-- epic:{PLAN} step:1 -->\nEpic: {PLAN}, step 1\n\n"), body)
        self.assertIn("## Tasks\nIntro sentence.\n\n1. **a**: do a\n2. **b**: do b\n   more b\n\n## Done when\n", body)
        self.assertIn("## Done when\n1. runs `a | b`\n2. exits 0\n\n## Status\ntodo\n", body)
        self.assertNotIn("Not done", body)

    def test_tags_in_code_spans_stay_in_their_item(self):
        _, body = self.created("<ol><li>write `<ol>` and `<li>`</li><li>keep `<br>` and `</ol>`</li></ol>", "it works")
        self.assertIn("## Tasks\n1. write `<ol>` and `<li>`\n2. keep `<br>` and `</ol>`\n\n", body)

    def test_a_cell_without_ol_turns_br_into_newlines(self):
        _, body = self.created("one<br>two `<br>`", "x<br>y")
        self.assertIn("## Tasks\none\ntwo `<br>`\n\n## Done when\nx\ny\n\n## Status", body)

    def test_text_after_the_list_follows_as_a_paragraph(self):
        _, body = self.created("<ol><li>a</li></ol>Then more.", "it works")
        self.assertIn("## Tasks\n1. a\n\nThen more.\n\n", body)

    def test_malformed_list_markup_stops(self):
        cases = {
            "an unclosed li": "<ol><li>a</li><li>b</ol>",
            "text between items": "<ol><li>a</li> stray <li>b</li></ol>",
            "a nested ol": "<ol><li>a<ol><li>n</li></ol>tail</li><li>b</li></ol>",
            "an unclosed ol": "<ol><li>a</li>",
            "an li outside the ol": "<li>a</li>",
            "a second ol": "<ol><li>a</li></ol><ol><li>b</li></ol>",
        }
        for name, cell in cases.items():
            with self.subTest(name):
                self.set_rows(("TOP", "1", "Alpha", SUMMARY, cell, "it works", "todo"))
                self.assert_stops("list markup", cell)

    def test_ol_row_in_sync_prints_nothing_to_do(self):
        self.set_rows(("TOP", "1", "Alpha", SUMMARY, "Intro.<ol><li>one</li><li>two</li></ol>", "<ol><li>it works</li></ol>", "todo"))
        self.sync("--yes")
        body = self.writes()[0]
        body = body[body.index("--body") + 1]
        self.add_api_issue(7, "1", "Alpha", "todo", body=body)
        res = self.sync()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("in sync: nothing to do", res.stdout)


FIXTURES = SOURCE / "tests" / "fixtures" / "plans"
PREFIX_FIXTURES = SOURCE / "tests" / "fixtures" / "plans-prefix"
PREFIXES = {"brain": "BRN", "extraction": "EXT", "job-refactor": "JOB", "mutant-workflow": "MUT",
            "prefix-epic": "PFX", "prose-workflow": "PRW", "tests-refactor": "TST"}
OLD_HEAD = "| # | Step | Description | Done when | Not done | Status |\n|---|---|---|---|---|---|\n"
NEW_HEAD = "| Prefix | # | Step | Summary | Tasks | Done when | Status |\n|---|---|---|---|---|---|---|\n"
SIX_HEAD = "| Prefix | # | Step | Description | Done when | Status |\n|---|---|---|---|---|---|\n"


def rows(text):
    """The cells of each Steps-table row after the header and separator."""
    lines = [l for l in text.splitlines() if l.startswith("|")][2:]
    return [[c.strip() for c in re.split(r"(?<!\\)\|", l)[1:-1]] for l in lines]


def bare(cell):
    """A cell without its list markup: lettered markers, the <br> before them, and <ol>/<li> tags."""
    cell = re.sub(r"</?(ol|li)>", "", cell)
    return re.sub(r"^\([a-z]\) ", "", re.sub(r"<br>\([a-z]\) ", "", cell))


class ConvertTableTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def convert(self, path, prefix):
        return subprocess.run([str(SOURCE / CONVERT), str(path), prefix], capture_output=True, text=True)

    def copy(self, topic, folder=FIXTURES):
        path = self.tmp / f"{topic}.md"
        shutil.copy(folder / f"{topic}.md", path)
        return path

    def write(self, *rows, head=OLD_HEAD):
        path = self.tmp / "PLAN.md"
        path.write_text("# Plan\n\n## Steps\n\n" + head + "".join("| " + " | ".join(r) + " |\n" for r in rows) + "\n## Open\n")
        return path

    def test_executable(self):
        self.assertTrue(os.access(SOURCE / CONVERT, os.X_OK))

    def test_every_fixture_keeps_its_wording(self):
        self.assertEqual(sorted(p.stem for p in FIXTURES.glob("*.md")), sorted(PREFIXES))
        for topic, prefix in PREFIXES.items():
            with self.subTest(topic=topic):
                path = self.copy(topic)
                res = self.convert(path, prefix)
                self.assertEqual(res.returncode, 0, res.stderr)
                text = path.read_text()
                self.assertIn(NEW_HEAD, text)
                self.assertNotIn("Not done |", text)
                before, after = rows((FIXTURES / f"{topic}.md").read_text()), rows(text)
                self.assertEqual(len(after), len(before))
                for old, new in zip(before, after):
                    self.assertEqual(len(new), 7, new)
                    self.assertEqual(new[0], prefix)
                    self.assertEqual(new[1:3] + [new[6]], old[0:2] + [old[5]])
                    self.assertEqual(new[3], "")
                    self.assertEqual([bare(c) for c in new[4:6]], [bare(c) for c in old[2:4]])

    def test_lettered_cells_become_one_ol(self):
        path = self.copy("prose-workflow")
        self.convert(path, "PRW")
        for row in rows(path.read_text()):
            for cell in row[4:6]:
                self.assertNotRegex(cell, r"(^|<br>)\(a\) ")

    def test_prefix_epic_step_1_keeps_its_code_spans(self):
        old = next(r for r in rows((FIXTURES / "prefix-epic.md").read_text()) if r[0] == "1")
        path = self.copy("prefix-epic")
        self.convert(path, "PFX")
        new = next(r for r in rows(path.read_text()) if r[1] == "1")
        for before, after in zip(old[2:4], new[4:6]):
            spans = re.findall(r"`[^`]*`", before)
            self.assertEqual(re.findall(r"`[^`]*`", after), spans)
        for span in ("`<ol>`", "`<li>`", "`<br>`", "`<PREFIX>-<#>-<Name>`"):
            self.assertIn(span, new[4])

    def test_intro_and_br_inside_an_item_are_kept(self):
        path = self.write(("1", "Alpha", "Intro.<br>(a) one<br>two<br>(c) still one<br>(b) b `<br>(c) x`", "it works", "", "todo"))
        self.assertEqual(self.convert(path, "TOP").returncode, 0)
        [row] = rows(path.read_text())
        self.assertEqual(row[4], "Intro.<ol><li>one<br>two<br>(c) still one</li><li>b `<br>(c) x`</li></ol>")

    def test_only_table_lines_change(self):
        path = self.write(("1", "Alpha", "(a) one<br>(b) two", "(a) runs `a \\| b`", "", "todo"))
        text = path.read_text()
        self.assertEqual(self.convert(path, "TOP").returncode, 0)
        self.assertEqual(path.read_text(), text.replace(
            OLD_HEAD + "| 1 | Alpha | (a) one<br>(b) two | (a) runs `a \\| b` |  | todo |\n",
            NEW_HEAD +
            "| TOP | 1 | Alpha |  | <ol><li>one</li><li>two</li></ol> | <ol><li>runs `a \\| b`</li></ol> | todo |\n"))

    def test_crlf_line_endings_are_kept(self):
        path = self.tmp / "PLAN.md"
        text = "# Plan\r\n\r\n## Steps\r\n\r\n" + OLD_HEAD.replace("\n", "\r\n") + "| 1 | Alpha | (a) one<br>(b) two | it works |  | todo |\r\n\r\n## Open\r\n"
        path.write_bytes(text.encode())
        res = self.convert(path, "TOP")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(path.read_bytes(), text.replace(
            OLD_HEAD.replace("\n", "\r\n") + "| 1 | Alpha | (a) one<br>(b) two | it works |  | todo |\r\n",
            NEW_HEAD.replace("\n", "\r\n") +
            "| TOP | 1 | Alpha |  | <ol><li>one</li><li>two</li></ol> | it works | todo |\r\n").encode())

    def test_a_cell_without_letters_is_left_as_it_is(self):
        path = self.write(("1", "Alpha", "Plain text<br>more", "x<br>(b) y", "", "todo"))
        self.assertEqual(self.convert(path, "TOP").returncode, 0)
        [row] = rows(path.read_text())
        self.assertEqual(row[4:6], ["Plain text<br>more", "x<br>(b) y"])

    def test_a_second_run_changes_nothing(self):
        path = self.copy("extraction")
        self.assertEqual(self.convert(path, "EXT").returncode, 0)
        text = path.read_bytes()
        res = self.convert(path, "EXT")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("already has the new Steps table", res.stdout)
        self.assertEqual(path.read_bytes(), text)

    def test_every_prefix_fixture_gets_an_empty_summary(self):
        self.assertEqual(sorted(p.stem for p in PREFIX_FIXTURES.glob("*.md")), sorted(PREFIXES))
        for topic, prefix in PREFIXES.items():
            with self.subTest(topic=topic):
                path = self.copy(topic, PREFIX_FIXTURES)
                res = self.convert(path, prefix)
                self.assertEqual(res.returncode, 0, res.stderr)
                text = path.read_text()
                self.assertIn(NEW_HEAD, text)
                before, after = rows((PREFIX_FIXTURES / f"{topic}.md").read_text()), rows(text)
                self.assertEqual(len(after), len(before))
                for old, new in zip(before, after):
                    self.assertEqual(len(new), 7, new)
                    self.assertEqual(new[0:3] + [new[6]], old[0:3] + [old[5]])
                    self.assertEqual(new[3], "")
                    self.assertEqual(new[4:6], old[3:5])

    def test_a_second_run_on_a_prefix_fixture_changes_nothing(self):
        for topic, prefix in PREFIXES.items():
            with self.subTest(topic=topic):
                path = self.copy(topic, PREFIX_FIXTURES)
                self.assertEqual(self.convert(path, prefix).returncode, 0)
                text = path.read_bytes()
                res = self.convert(path, prefix)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertIn("already has the new Steps table", res.stdout)
                self.assertEqual(path.read_bytes(), text)

    def test_a_six_column_row_changes_only_by_its_new_summary(self):
        path = self.write(("TOP", "1", "Alpha", "<ol><li>one</li></ol>", "runs `a \\| b`", "todo"), head=SIX_HEAD)
        text = path.read_text()
        self.assertEqual(self.convert(path, "TOP").returncode, 0)
        self.assertEqual(path.read_text(), text.replace(
            SIX_HEAD + "| TOP | 1 | Alpha | <ol><li>one</li></ol> | runs `a \\| b` | todo |\n",
            NEW_HEAD + "| TOP | 1 | Alpha |  | <ol><li>one</li></ol> | runs `a \\| b` | todo |\n"))

    def test_a_prefix_other_than_the_rows_is_refused(self):
        path = self.copy("brain", PREFIX_FIXTURES)
        self.assert_refused(path, "XYZ", "BRN", "XYZ")

    def assert_refused(self, path, prefix, *needles):
        text = path.read_bytes()
        res = self.convert(path, prefix)
        self.assertNotEqual(res.returncode, 0)
        for needle in needles:
            self.assertIn(needle, res.stderr)
        self.assertEqual(path.read_bytes(), text)

    def test_a_filled_not_done_cell_is_refused(self):
        path = self.write(("1", "Alpha", "a", "b", "", "todo"), ("2", "Beta", "a", "b", "(a) left: why", "done"),
                          ("3", "Gamma", "a", "b", "x", "done"))
        self.assert_refused(path, "TOP", "step 2, 3")

    def test_a_bad_prefix_is_refused(self):
        path = self.copy("brain")
        for bad in ("BR", "brn", "BRNX", "B1N"):
            with self.subTest(bad=bad):
                self.assert_refused(path, bad, "three capital letters")

    def test_other_tables_and_no_table_are_refused(self):
        four = self.write(("1", "a", "b", "todo"), head="| # | Step | Done when | Status |\n|---|---|---|---|\n")
        self.assert_refused(four, "TOP", "neither")
        none = self.tmp / "none.md"
        none.write_text("# Plan\n\n## Steps\n\nNone yet.\n")
        self.assert_refused(none, "TOP", "no Steps table")
