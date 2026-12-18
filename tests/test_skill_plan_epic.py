"""The plan-epic skill and its sync-issues script."""

import json
import re
import shutil
import sys
import unittest

from tests.harness import SOURCE, Env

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


PLAN = "docs/topic/PLAN.md"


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
        rows = "".join(f"| {n} | **{name}:** Do {name}. | {name} works | {status} |\n" for n, name, status in steps)
        plan = self.repo / PLAN
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text("# Plan\n\n## Steps\n\n| # | Step | Done when | Status |\n| - | - | - | - |\n" + rows)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "plan")

    def body(self, num, name, status):
        return (f"<!-- epic:{PLAN} step:{num} -->\nEpic: {PLAN}, step {num}\n\n"
                f"## Description\nDo {name}.\n\n## Done when\n{name} works\n\n## Status\n{status}\n")

    def add_api_issue(self, number, num, name, status, title=None, body=None, labels=("factory",), state="open"):
        self.fixtures.setdefault("api_issues", []).append({
            "number": number, "title": title or f"{num} {name}",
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
        self.assertEqual(call[call.index("--title") + 1], "1 Alpha")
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
        self.assertEqual(call[call.index("--title") + 1], "1 Alpha")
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
        self.assertEqual([c[c.index("--title") + 1] for c in calls], ["14 Beta", "8j Gamma"])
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

    # ---- six-column table

    SIX_HEAD = "| # | Step | Description | Done when | Not done | Status |\n| - | - | - | - | - | - |\n"

    def set_plan6(self, *rows, head=SIX_HEAD):
        """rows are (number, step, description, done when, not done, status) tuples."""
        text = "".join("| " + " | ".join(r) + " |\n" for r in rows)
        plan = self.repo / PLAN
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text("# Plan\n\n## Steps\n\n" + head + text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "plan")

    def created(self):
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        [call] = self.writes()
        return call[call.index("--title") + 1], call[call.index("--body") + 1]

    def test_six_columns_title_comes_from_the_step_cell(self):
        for cell in ("Alpha", "**Alpha:**", "Alpha."):
            self.set_plan6(("1", cell, "Intro.", "it works", "", "todo"))
            title, _ = self.created()
            self.assertEqual(title, "1 Alpha")
            (self.gh_dir / "calls.jsonl").unlink(missing_ok=True)

    def test_six_columns_br_becomes_newline_but_not_in_backticks(self):
        self.set_plan6(("1", "Alpha", "(a) **a**: do a<br>(b) **b**: see `<br>`",
                        "x<br>y", "", "todo"))
        _, body = self.created()
        self.assertIn("## Description\n(a) **a**: do a\n(b) **b**: see `<br>`\n\n", body)
        self.assertIn("## Done when\nx\ny\n\n## Status", body)

    def test_six_columns_lettered_done_when_becomes_a_numbered_list(self):
        done = "(a) runs `a \\| b`<br>(b) prints `<br>` as typed<br>(c) exits 0"
        self.set_plan6(("1", "Alpha", "Intro.", done, "", "todo"))
        _, body = self.created()
        self.assertIn("## Done when\n(a) runs `a | b`\n(b) prints `<br>` as typed\n(c) exits 0\n\n## Status", body)

    def test_six_columns_lettered_done_when_row_in_sync_prints_nothing_to_do(self):
        self.set_plan6(("1", "Alpha", "Intro.", "(a) one<br>(b) two", "", "todo"))
        self.sync("--yes")
        body = self.writes()[0]
        body = body[body.index("--body") + 1]
        (self.gh_dir / "calls.jsonl").unlink(missing_ok=True)
        self.add_api_issue(7, "1", "Alpha", "todo", body=body)
        res = self.sync()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("in sync: nothing to do", res.stdout)

    def test_six_columns_not_done_section_only_when_set(self):
        self.set_plan6(("1", "Alpha", "Intro.", "it works", "", "todo"))
        _, body = self.created()
        self.assertNotIn("## Not done", body)
        (self.gh_dir / "calls.jsonl").unlink(missing_ok=True)
        self.set_plan6(("1", "Alpha", "Intro.", "it works", "(a) a: b<br>(b) c: d", "done 2026-01-01 (#2)"))
        self.add_api_issue(7, "1", "Alpha", "todo")
        res = self.sync("--yes")
        self.assertEqual(res.returncode, 0, res.stderr)
        edit = next(c for c in self.writes() if c[:2] == ["issue", "edit"])
        want = edit[edit.index("--body") + 1]
        self.assertIn("## Done when\nit works\n\n## Not done\n(a) a: b\n(b) c: d\n\n## Status\n", want)

    def test_six_columns_row_in_sync_prints_nothing_to_do(self):
        self.set_plan6(("1", "Alpha", "Do Alpha.", "Alpha works", "", "todo"))
        self.add_api_issue(7, "1", "Alpha", "todo")
        res = self.sync()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("in sync: nothing to do", res.stdout)

    def test_six_columns_missing_column_is_an_error(self):
        head = "| # | Step | Description | Done when | Status |\n| - | - | - | - | - |\n"
        self.set_plan6(("1", "Alpha", "Intro.", "it works", "todo"), head=head)
        res = self.sync()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not done", res.stderr)
        self.assertEqual(self.writes(), [])
