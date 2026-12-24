"""The README's demo jobs in docs/assets/screens/jobs/: only reports, scrubbed, each in the state its events end in,
and each set-back card showing the real time from its job's start to its cut."""

import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1]
SCREENS = SOURCE / "docs" / "assets" / "screens"
DONE = ("merged", "rejected")
HOME = re.compile(r"/(?:Users|home)/")
NUMBERED = re.compile(r"(?:round|decision)-([0-9]+)(?:\.md)?")
# A heading as criterion 4's `grep '^## Brain context'` finds it, whatever follows on the line.
BRAIN_CONTEXT = re.compile(r"^## Brain context", re.M)
# The brain's folders of notes. Its skills/ is left out: this repo's own .claude/skills/<name>/SKILL.md paths match it.
BRAIN_FOLDERS = ("archive", "decisions", "guidelines", "inbox", "intents", "notes", "projects", "sources")
# A brain file named by its path: taste.md, or a .md file anywhere under one of BRAIN_FOLDERS.
BRAIN_FILE = re.compile(r"\b(?:taste\.md|(?:%s)/(?:[\w.-]+/)*[\w.-]+\.md)" % "|".join(BRAIN_FOLDERS))


def load_capture():
    spec = importlib.util.spec_from_file_location("screens_capture", SCREENS / "capture.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def job_problems(folder, capture):
    """One line per way the demo job in folder breaks requirement 12 of the screenshots spec, with the card's start
    worked out by capture.py (`capture`, the loaded module) at its CLOCK."""
    name = folder.name
    problems = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if path.is_dir() and path.name == "pr-tour":
            problems.append(f"{name}: has a pr-tour/ folder")
        elif path.is_file() and rel not in ("job.json", "events.jsonl") and path.suffix != ".md":
            problems.append(f"{name}: {rel} is not job.json, events.jsonl or a .md file")
        text = path.read_text(errors="replace") if path.is_file() else ""
        if HOME.search(text):
            problems.append(f"{name}: {rel} holds a home path")
        if BRAIN_CONTEXT.search(text):
            problems.append(f"{name}: {rel} has a Brain context section")
        if m := BRAIN_FILE.search(text):
            problems.append(f"{name}: {rel} names the brain file {m.group(0)}")
    job = json.loads((folder / "job.json").read_text())
    events = capture.read_events(folder)
    problems += [f"{name}: job.json has the {key} field" for key in ("brain", "worktree") if key in job]
    problems += [f"{name}: events.jsonl line {n} has the key field" for n, e in enumerate(events, 1) if "key" in e]
    advances = [e for e in events if e.get("kind") == "advance"]
    last = advances[-1]
    if (job["stage"], job["round"]) != (last["to"], last["round"]):
        problems.append(f"{name}: job.json is {job['stage']} round {job['round']}, its last advance is "
                        f"{last['to']} round {last['round']}")
    for path in sorted(folder.iterdir()):
        m = NUMBERED.fullmatch(path.name)
        if m and int(m.group(1)) > job["round"]:
            problems.append(f"{name}: {path.name} is past round {job['round']}")
    if job["stage"] not in DONE:
        if job.get("ended") is not None:
            problems.append(f"{name}: ended is set in {job['stage']}")
        problems += [f"{name}: job.json has the {key} field in {job['stage']}" for key in ("merged_by", "archived")
                     if key in job]
        shown = capture.ts(capture.CLOCK) - capture.ts(capture.shifted_started(job, events, capture.CLOCK))
        real = capture.ts(last["at"]) - capture.ts(job["started"])
        if shown != real:
            problems.append(f"{name}: the card shows {shown} at the clock, the job took {real} to its cut")
    return problems


def problems(jobs_dir, capture):
    return [p for folder in sorted(jobs_dir.iterdir()) if folder.is_dir() for p in job_problems(folder, capture)]


class DemoJobsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture = load_capture()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.jobs = Path(tmp.name) / "jobs"
        shutil.copytree(SCREENS / "jobs", self.jobs)

    def check(self):
        return problems(self.jobs, self.capture)

    def append(self, rel, text):
        path = self.jobs / rel
        path.write_text(path.read_text() + text)

    def edit_job(self, job_id, **fields):
        path = self.jobs / job_id / "job.json"
        job = json.loads(path.read_text())
        job.update(fields)
        path.write_text(json.dumps(job))

    def test_the_demo_jobs_have_no_problem(self):
        self.assertEqual(problems(SCREENS / "jobs", self.capture), [])

    def test_a_file_that_is_not_a_report(self):
        (self.jobs / "159-DSB-11-archive-and-unarchive" / "checks.log").write_text("ok\n")
        self.assertEqual(self.check(), ["159-DSB-11-archive-and-unarchive: checks.log is not job.json, "
                                        "events.jsonl or a .md file"])

    def test_a_pr_tour_folder(self):
        (self.jobs / "159-DSB-11-archive-and-unarchive" / "pr-tour").mkdir()
        self.assertEqual(self.check(), ["159-DSB-11-archive-and-unarchive: has a pr-tour/ folder"])

    def test_a_brain_or_worktree_field(self):
        self.edit_job("161-DSB-14-the-redesign", brain={"commit": "abc"}, worktree=".worktrees/x")
        self.assertEqual(self.check(), ["161-DSB-14-the-redesign: job.json has the brain field",
                                        "161-DSB-14-the-redesign: job.json has the worktree field"])

    def test_a_mac_home_path(self):
        self.append("155-MUT-7a-remove-a-reviewer/round-1/review-code.md", "\nSee /" + "Users/demo/x.\n")
        self.assertEqual(self.check(), ["155-MUT-7a-remove-a-reviewer: round-1/review-code.md holds a home path"])

    def test_a_linux_home_path(self):
        self.append("155-MUT-7a-remove-a-reviewer/round-1/review-code.md", "\nSee /" + "home/demo/x.\n")
        self.assertEqual(self.check(), ["155-MUT-7a-remove-a-reviewer: round-1/review-code.md holds a home path"])

    def test_a_home_path_in_job_json(self):
        self.edit_job("170-PBP-2-dashboard-guide", note="/" + "Users/demo/x")
        self.assertEqual(self.check(), ["170-PBP-2-dashboard-guide: job.json holds a home path"])

    def test_a_home_path_in_events(self):
        line = json.dumps({"kind": "note", "out": "/" + "home/demo/x"})
        self.append("162-IMP-2-warn-when-the/events.jsonl", line + "\n")
        self.assertEqual(self.check(), ["162-IMP-2-warn-when-the: events.jsonl holds a home path"])

    def test_a_brain_context_section(self):
        self.append("160-DSB-13-light-mode/spec.md", "\n## Brain context\n- a line\n")
        self.assertEqual(self.check(), ["160-DSB-13-light-mode: spec.md has a Brain context section"])

    def test_a_brain_context_heading_with_more_on_its_line(self):
        self.append("160-DSB-13-light-mode/spec.md", "\n## Brain context \r\n- a line\n")
        self.assertEqual(self.check(), ["160-DSB-13-light-mode: spec.md has a Brain context section"])

    def test_a_brain_context_section_in_another_report(self):
        self.append("155-MUT-7a-remove-a-reviewer/build.md", "\n## Brain context\n- a line\n")
        self.assertEqual(self.check(), ["155-MUT-7a-remove-a-reviewer: build.md has a Brain context section"])

    def test_a_brain_file_named_in_each_brain_folder(self):
        for folder in ("archive", "decisions", "guidelines", "inbox", "intents", "notes", "projects", "sources"):
            with self.subTest(folder=folder):
                self.setUp()
                self.append("155-MUT-7a-remove-a-reviewer/build.md", f"\nSee {folder}/a-private-note.md.\n")
                self.assertEqual(self.check(), ["155-MUT-7a-remove-a-reviewer: build.md names the brain file "
                                                f"{folder}/a-private-note.md"])

    def test_a_brain_file_in_a_nested_folder(self):
        self.append("155-MUT-7a-remove-a-reviewer/build.md", "\nSee notes/sub/a-private-note.md.\n")
        self.assertEqual(self.check(), ["155-MUT-7a-remove-a-reviewer: build.md names the brain file "
                                        "notes/sub/a-private-note.md"])

    def test_taste_named(self):
        self.append("161-DSB-14-the-redesign/spec.md", "\nAs taste.md says.\n")
        self.assertEqual(self.check(), ["161-DSB-14-the-redesign: spec.md names the brain file taste.md"])

    def test_a_checks_key(self):
        path = self.jobs / "170-PBP-2-dashboard-guide" / "events.jsonl"
        lines = path.read_text().splitlines()
        lines[4] = json.dumps({**json.loads(lines[4]), "key": "0" * 64})
        path.write_text("\n".join(lines) + "\n")
        self.assertEqual(self.check(), ["170-PBP-2-dashboard-guide: events.jsonl line 5 has the key field"])

    def test_a_stage_the_events_dont_end_in(self):
        self.edit_job("172-PBP-3a-guide-names-every", stage="merged")
        self.assertEqual(self.check(), ["172-PBP-3a-guide-names-every: job.json is merged round 2, its last "
                                        "advance is approved round 2"])

    def test_a_round_the_events_dont_end_in(self):
        self.edit_job("172-PBP-3a-guide-names-every", round=3)
        self.assertEqual(self.check(), ["172-PBP-3a-guide-names-every: job.json is approved round 3, its last "
                                        "advance is approved round 2"])

    def test_a_round_past_the_jobs_round(self):
        (self.jobs / "168-DSB-14a-card-links-one" / "round-9").mkdir()
        (self.jobs / "168-DSB-14a-card-links-one" / "decision-4.md").write_text("APPROVE\n")
        self.assertEqual(self.check(), ["168-DSB-14a-card-links-one: decision-4.md is past round 3",
                                        "168-DSB-14a-card-links-one: round-9 is past round 3"])

    def test_an_end_or_merge_field_before_done(self):
        self.edit_job("162-IMP-2-warn-when-the", ended="2026-12-23T19:19:56Z", merged_by="factory",
                      archived="2026-12-24T00:00:00Z")
        self.assertEqual(self.check(), ["162-IMP-2-warn-when-the: ended is set in review",
                                        "162-IMP-2-warn-when-the: job.json has the merged_by field in review",
                                        "162-IMP-2-warn-when-the: job.json has the archived field in review"])

    def test_a_start_that_shows_the_wrong_time(self):
        set_back = sorted(f.name for f in self.jobs.iterdir()
                          if json.loads((f / "job.json").read_text())["stage"] not in DONE)
        with mock.patch.object(self.capture, "shifted_started", lambda job, events, clock: job["started"]):
            found = self.check()
        self.assertEqual([p.split(":")[0] for p in found], set_back)
        self.assertTrue(all("the card shows" in p for p in found), found)

    def test_shifted_started_leaves_a_merged_job(self):
        self.assert_unshifted("159-DSB-11-archive-and-unarchive")

    def test_shifted_started_leaves_a_rejected_job(self):
        self.assert_unshifted("114-PRW-18-smoke-runs")

    def assert_unshifted(self, job_id):
        folder = SCREENS / "jobs" / job_id
        job = json.loads((folder / "job.json").read_text())
        events = self.capture.read_events(folder)
        self.assertEqual(self.capture.shifted_started(job, events, self.capture.CLOCK), job["started"])

    def test_shifted_started_gives_the_time_to_the_cut(self):
        job = {"stage": "build", "started": "2026-12-24T01:04:17Z"}
        events = [{"kind": "advance", "at": "2026-12-24T02:04:42.279206Z", "to": "build", "round": 3},
                  {"kind": "checks", "at": "2026-12-24T02:05:00Z"}]
        self.assertEqual(self.capture.shifted_started(job, events, "2026-12-24T16:00:00Z"),
                         "2026-12-24T14:59:34.720794Z")


if __name__ == "__main__":
    unittest.main()
