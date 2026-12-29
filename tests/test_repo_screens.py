"""The README's screenshots: the four images, their legends, the one committed demo job in docs/assets/screens/jobs/
(only reports, scrubbed, in the state its events end in), capture.py's copy, scrub and cut of a job into its temp
folder, and which runs of it replace the images."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1]
SCREENS = SOURCE / "docs" / "assets" / "screens"
DONE = ("merged", "rejected")
JOB = "159-DSB-11-archive-and-unarchive"
SHOTS = ("dashboard.png", "dashboard-callouts.png", "drawer.png", "card.png")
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
        elif path.name == "digest.md":
            problems.append(f"{name}: {rel} is the brain's private text")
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
        path = self.jobs / JOB / rel
        path.write_text(path.read_text() + text)

    def edit_job(self, **fields):
        path = self.jobs / JOB / "job.json"
        job = json.loads(path.read_text())
        job.update(fields)
        path.write_text(json.dumps(job))

    def set_back_to_approved(self):
        """Cut the copy's events at its approve -> approved move, and give job.json that stage."""
        path = self.jobs / JOB / "events.jsonl"
        path.write_text("".join(path.read_text().splitlines(keepends=True)[:17]))
        path = self.jobs / JOB / "job.json"
        job = json.loads(path.read_text())
        job.pop("merged_by")
        path.write_text(json.dumps({**job, "stage": "approved", "ended": None}))

    def test_the_committed_files(self):
        self.assertEqual(sorted(p.name for p in (SCREENS / "jobs").iterdir()), [JOB])
        self.assertEqual(problems(SCREENS / "jobs", self.capture), [])
        for name in SHOTS:
            self.assertTrue((SCREENS / name).is_file(), name)
        self.assertEqual([n for n in ("run.html", "run.png", "board.png", "needs-human.png")
                          if (SCREENS / n).exists()], [])

    def test_a_file_that_is_not_a_report(self):
        (self.jobs / JOB / "checks.log").write_text("ok\n")
        self.assertEqual(self.check(), [f"{JOB}: checks.log is not job.json, events.jsonl or a .md file"])

    def test_a_digest_at_any_depth(self):
        for rel in ("digest.md", "round-1/digest.md"):
            with self.subTest(rel=rel):
                path = self.jobs / JOB / rel
                path.write_text("DIGEST: brain 0000000\n")
                self.assertEqual(self.check(), [f"{JOB}: {rel} is the brain's private text"])
                path.unlink()

    def test_a_pr_tour_folder(self):
        (self.jobs / JOB / "pr-tour").mkdir()
        self.assertEqual(self.check(), [f"{JOB}: has a pr-tour/ folder"])

    def test_a_brain_or_worktree_field(self):
        self.edit_job(brain={"commit": "abc"}, worktree=".worktrees/x")
        self.assertEqual(self.check(), [f"{JOB}: job.json has the brain field",
                                        f"{JOB}: job.json has the worktree field"])

    def test_a_mac_home_path(self):
        self.append("round-1/review-code.md", "\nSee /" + "Users/demo/x.\n")
        self.assertEqual(self.check(), [f"{JOB}: round-1/review-code.md holds a home path"])

    def test_a_linux_home_path(self):
        self.append("round-1/review-code.md", "\nSee /" + "home/demo/x.\n")
        self.assertEqual(self.check(), [f"{JOB}: round-1/review-code.md holds a home path"])

    def test_a_home_path_in_job_json(self):
        self.edit_job(note="/" + "Users/demo/x")
        self.assertEqual(self.check(), [f"{JOB}: job.json holds a home path"])

    def test_a_home_path_in_events(self):
        self.append("events.jsonl", json.dumps({"kind": "note", "out": "/" + "home/demo/x"}) + "\n")
        self.assertEqual(self.check(), [f"{JOB}: events.jsonl holds a home path"])

    def test_a_brain_context_section(self):
        self.append("spec.md", "\n## Brain context\n- a line\n")
        self.assertEqual(self.check(), [f"{JOB}: spec.md has a Brain context section"])

    def test_a_brain_context_heading_with_more_on_its_line(self):
        self.append("spec.md", "\n## Brain context \r\n- a line\n")
        self.assertEqual(self.check(), [f"{JOB}: spec.md has a Brain context section"])

    def test_a_brain_context_section_in_another_report(self):
        self.append("build.md", "\n## Brain context\n- a line\n")
        self.assertEqual(self.check(), [f"{JOB}: build.md has a Brain context section"])

    def test_a_brain_file_named_in_each_brain_folder(self):
        for folder in ("archive", "decisions", "guidelines", "inbox", "intents", "notes", "projects", "sources"):
            with self.subTest(folder=folder):
                self.setUp()
                self.append("build.md", f"\nSee {folder}/a-private-note.md.\n")
                self.assertEqual(self.check(), [f"{JOB}: build.md names the brain file {folder}/a-private-note.md"])

    def test_a_brain_file_in_a_nested_folder(self):
        self.append("build.md", "\nSee notes/sub/a-private-note.md.\n")
        self.assertEqual(self.check(), [f"{JOB}: build.md names the brain file notes/sub/a-private-note.md"])

    def test_a_brain_file_two_folders_down(self):
        self.append("build.md", "\nSee projects/x/y/a-private-note.md.\n")
        self.assertEqual(self.check(), [f"{JOB}: build.md names the brain file projects/x/y/a-private-note.md"])

    def test_taste_named(self):
        self.append("spec.md", "\nAs taste.md says.\n")
        self.assertEqual(self.check(), [f"{JOB}: spec.md names the brain file taste.md"])

    def test_a_brain_note_named_in_job_json(self):
        self.edit_job(note={"files": ["guidelines/a-private-note.md"]})
        self.assertEqual(self.check(), [f"{JOB}: job.json names the brain file guidelines/a-private-note.md"])

    def test_a_checks_key(self):
        path = self.jobs / JOB / "events.jsonl"
        lines = path.read_text().splitlines()
        lines[4] = json.dumps({**json.loads(lines[4]), "key": "0" * 64})
        path.write_text("\n".join(lines) + "\n")
        self.assertEqual(self.check(), [f"{JOB}: events.jsonl line 5 has the key field"])

    def test_a_stage_the_events_dont_end_in(self):
        self.edit_job(stage="rejected")
        self.assertEqual(self.check(), [f"{JOB}: job.json is rejected round 3, its last advance is merged round 3"])

    def test_a_round_the_events_dont_end_in(self):
        self.edit_job(round=2)
        self.assertEqual(self.check(), [f"{JOB}: job.json is merged round 2, its last advance is merged round 3",
                                        f"{JOB}: decision-3.md is past round 2", f"{JOB}: round-3 is past round 2"])

    def test_a_round_past_the_jobs_round(self):
        (self.jobs / JOB / "round-9").mkdir()
        (self.jobs / JOB / "decision-4.md").write_text("APPROVE\n")
        self.assertEqual(self.check(), [f"{JOB}: decision-4.md is past round 3", f"{JOB}: round-9 is past round 3"])

    def test_an_end_or_merge_field_before_done(self):
        self.set_back_to_approved()
        self.assertEqual(self.check(), [])
        self.edit_job(ended="2026-12-22T22:18:45Z", merged_by="factory", archived="2026-12-24T00:00:00Z")
        self.assertEqual(self.check(), [f"{JOB}: ended is set in approved",
                                        f"{JOB}: job.json has the merged_by field in approved",
                                        f"{JOB}: job.json has the archived field in approved"])

    def test_a_start_that_shows_the_wrong_time(self):
        self.set_back_to_approved()
        with mock.patch.object(self.capture, "shifted_started", lambda job, events, clock: job["started"]):
            found = self.check()
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith(f"{JOB}: the card shows"), found)

    def test_shifted_started_leaves_a_merged_job(self):
        self.assert_unshifted({"stage": "merged"})

    def test_shifted_started_leaves_a_rejected_job(self):
        self.assert_unshifted({"stage": "rejected"})

    def assert_unshifted(self, fields):
        job = {**json.loads((SCREENS / "jobs" / JOB / "job.json").read_text()), **fields}
        events = self.capture.read_events(SCREENS / "jobs" / JOB)
        self.assertEqual(self.capture.shifted_started(job, events, self.capture.CLOCK), job["started"])

    def test_shifted_started_gives_the_time_to_the_cut(self):
        job = {"stage": "build", "started": "2026-12-24T01:04:17Z"}
        events = [{"kind": "advance", "at": "2026-12-24T02:04:42.279206Z", "to": "build", "round": 3},
                  {"kind": "checks", "at": "2026-12-24T02:05:00Z"}]
        self.assertEqual(self.capture.shifted_started(job, events, "2026-12-24T16:00:00Z"),
                         "2026-12-24T14:59:34.720794Z")


class CopyJobTest(unittest.TestCase):
    """capture.copy_job on a source made from the committed job, with what a real job folder holds added back."""

    @classmethod
    def setUpClass(cls):
        cls.capture = load_capture()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "source" / JOB
        self.dest = Path(tmp.name) / "dest" / JOB
        shutil.copytree(SCREENS / "jobs" / JOB, self.source)
        self.dest.mkdir(parents=True)
        self.brain = {"commit": "0" * 40, "files": ["taste.md"], "added": []}
        home = "/" + "Users/demo"
        job = json.loads((self.source / "job.json").read_text())
        job.update(brain=self.brain, worktree=f"{home}/code/x/.worktrees/{JOB}")
        (self.source / "job.json").write_text(json.dumps(job))
        spec = (self.source / "spec.md").read_text()
        (self.source / "spec.md").write_text(spec.replace("\n## ", "\n## Brain context\n- taste.md, a rule\n\n## ", 1))
        events = (self.source / "events.jsonl").read_text().splitlines()
        events[4] = json.dumps({**json.loads(events[4]), "key": "0" * 64})
        (self.source / "events.jsonl").write_text("\n".join(events) + "\n")
        with (self.source / "round-1" / "checks.md").open("a") as f:
            f.write(f"\nRan in {home}/code/x.\n")
        (self.source / "checks.log").write_text("ok\n")
        (self.source / "pr-tour").mkdir()
        (self.source / "pr-tour" / "tour-482.html").write_text("<p>tour</p>\n")

    # The temp copy keeps the brain field, which the committed files never may.
    BRAIN_KEPT = [f"{JOB}: job.json names the brain file taste.md", f"{JOB}: job.json has the brain field"]

    def copied(self):
        return json.loads((self.dest / "job.json").read_text())

    def test_a_whole_copy_is_scrubbed_and_keeps_the_brain(self):
        self.capture.copy_job(self.source, self.dest, None)
        self.assertEqual(problems(self.dest.parent, self.capture), self.BRAIN_KEPT)
        self.assertEqual(self.copied()["brain"], self.brain)
        self.assertEqual(sorted(p.relative_to(self.dest).as_posix() for p in self.dest.rglob("*") if p.is_file()),
                         sorted(p.relative_to(SCREENS / "jobs" / JOB).as_posix()
                                for p in (SCREENS / "jobs" / JOB).rglob("*") if p.is_file()))
        self.assertIn("Ran in ~/code/x.", (self.dest / "round-1" / "checks.md").read_text())

    def test_the_whole_brain_context_is_dropped_and_the_sections_around_it_kept(self):
        (self.source / "spec.md").write_text(
            "# Spec\n\n## Context\nbefore\n\n## Brain context\n### Rules that apply\n- `rules/a.md`: secret one\n\n"
            "### Not for this job\nNone.\n\n### Notes\n#### notes/b.md\nRoles: builder\n> secret two\n"
            "> ## Quoted heading\n> secret three\n\n## Requirements\n1. after\n")
        self.capture.copy_job(self.source, self.dest, None)
        self.assertEqual((self.dest / "spec.md").read_text(),
                         "# Spec\n\n## Context\nbefore\n\n## Requirements\n1. after\n")

    def edit_source_job(self, **fields):
        path = self.source / "job.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **fields}))

    def write_events(self, *events):
        (self.source / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))

    def written_at(self, iso, *names):
        """Set the source reports named, or every one, as last written at iso."""
        at = self.capture.ts(iso).timestamp()
        for path in [self.source / n for n in names] or self.source.rglob("*.md"):
            os.utime(path, (at, at))

    def test_a_home_path_in_events_is_scrubbed_and_the_text_around_it_kept(self):
        home = "/" + "Users/demo"
        event = {"at": "2026-12-22T22:18:45Z", "kind": "advance", "to": "merged", "round": 3}
        self.write_events({**event, "out": f"{home}/a and {home}/b", "files": ["/" + "home/demo/y"],
                           "quoted": f'run in "{home}" now', "lines": f"{home}\nnext line"})
        self.capture.copy_job(self.source, self.dest, None)
        self.assertEqual(self.capture.read_events(self.dest),
                         [{**event, "out": "~/a and ~/b", "files": ["~/y"], "quoted": 'run in "~" now',
                           "lines": "~\nnext line"}])

    def test_a_home_path_in_job_json_is_scrubbed_and_the_text_around_it_kept(self):
        home = "/" + "Users/demo"
        self.edit_source_job(title=f'run in "{home}" now', facts=[{"fact": f"{home}\nnext line"}, f"{home}/x"],
                             notes={f"{home}/x": 1})
        self.capture.copy_job(self.source, self.dest, None)
        job = self.copied()
        self.assertEqual(job["title"], 'run in "~" now')
        self.assertEqual(job["facts"], [{"fact": "~\nnext line"}, "~/x"])
        self.assertEqual(job["notes"], {"~/x": 1})

    def test_a_linux_home_path_in_a_report_is_scrubbed(self):
        (self.source / "build.md").write_text("Ran in /" + "home/demo/x.\n")
        self.capture.copy_job(self.source, self.dest, None)
        self.assertEqual((self.dest / "build.md").read_text(), "Ran in ~/x.\n")

    def test_only_the_brain_context_section_is_removed(self):
        for name, text, left in (
                ("first", "# T\n\n## Brain context\n- a rule\n\n## Summary\n- s\n\n## Design\nd\n",
                 "# T\n\n## Summary\n- s\n\n## Design\nd\n"),
                ("last", "# T\n\n## Summary\n- s\n\n## Brain context\n- a rule\n", "# T\n\n## Summary\n- s\n\n")):
            with self.subTest(section=name):
                (self.source / "spec.md").write_text(text)
                self.capture.copy_job(self.source, self.dest, None)
                self.assertEqual((self.dest / "spec.md").read_text(), left)

    def test_a_cut_at_spec_has_no_pr(self):
        self.capture.copy_job(self.source, self.dest, ("spec", 0))
        job = self.copied()
        self.assertEqual((job["stage"], job["pr"], job["pr_url"], "owners" in job), ("spec", None, None, False))

    def test_a_cut_drops_every_later_field(self):
        later = ("merged_by", "archived", "kept", "prose", "brief_add", "round_head", "last_picked")
        self.edit_source_job(**dict.fromkeys(later, "set later"))
        self.capture.copy_job(self.source, self.dest, ("build", 1))
        self.assertEqual([k for k in later if k in self.copied()], [])

    def test_a_report_written_at_the_cuts_own_time_is_kept(self):
        self.write_events({"at": "2026-12-22T22:00:00Z", "kind": "advance", "to": "approve", "round": 3})
        self.written_at("2026-12-22T22:00:00Z")
        self.written_at("2026-12-22T22:00:01Z", "pr-body.md")
        self.capture.copy_job(self.source, self.dest, ("approve", 3))
        self.assertTrue((self.dest / "build.md").exists())
        self.assertFalse((self.dest / "pr-body.md").exists())

    def test_a_cut_at_needs_info_reads_the_last_intake_report(self):
        self.write_events({"at": "2026-12-22T22:00:00Z", "kind": "advance", "to": "needs-info", "round": 0})
        for n, risk, rescoped in ((1, "low", "no"), (2, "high", "yes")):
            (self.source / f"intake-{n}.md").write_text(f"DECISION: NEEDS-INFO\nRISK: {risk}\nSURFACES: ui\n"
                                                        f"RESCOPED: {rescoped}\nTYPE: fix\n")
        self.written_at("2026-12-22T22:00:01Z")
        self.written_at("2026-12-22T21:59:00Z", "intake-1.md", "intake-2.md")
        self.capture.copy_job(self.source, self.dest, ("needs-info", 0))
        intake = self.copied()["intake"]
        self.assertEqual((intake["risk"], intake["rescoped"]), ("high", True))

    def test_a_cut_ends_at_its_move_and_leaves_out_later_reports(self):
        cut = self.capture.ts("2026-12-22T22:14:21.375244Z").timestamp()
        for path in self.source.rglob("*.md"):
            os.utime(path, (cut - 60, cut - 60))
        os.utime(self.source / "pr-body.md", (cut + 60, cut + 60))
        self.capture.copy_job(self.source, self.dest, ("approved", 3))
        job = self.copied()
        self.assertEqual((job["stage"], job["round"], job["ended"]), ("approved", 3, None))
        self.assertEqual([k for k in self.capture.LATER if k in job], [])
        self.assertEqual((job["gate"], job["pr"], job["brain"]), ("PASS", 482, self.brain))
        self.assertEqual(len(job["reviews"]), 7)
        self.assertFalse((self.dest / "pr-body.md").exists())
        self.assertEqual(self.capture.read_events(self.dest)[-1]["to"], "approved")
        self.assertEqual(problems(self.dest.parent, self.capture), self.BRAIN_KEPT)

    def test_a_cut_with_every_report_keeps_a_later_one(self):
        cut = self.capture.ts("2026-12-22T22:14:21.375244Z").timestamp()
        os.utime(self.source / "pr-body.md", (cut + 60, cut + 60))
        self.capture.copy_job(self.source, self.dest, ("approved", 3), every_report=True)
        self.assertTrue((self.dest / "pr-body.md").exists())
        self.assertEqual(self.copied()["stage"], "approved")

    def test_no_copy_holds_the_digest(self):
        cut = self.capture.ts("2026-12-22T22:14:21.375244Z").timestamp()
        for rel in ("digest.md", "round-1/digest.md"):
            (self.source / rel).write_text("DIGEST: brain 0000000\n")
            os.utime(self.source / rel, (cut - 60, cut - 60))
        for at, every_report in ((None, False), (("approved", 3), False), (("approved", 3), True)):
            with self.subTest(at=at, every_report=every_report):
                self.capture.copy_job(self.source, self.dest, at, every_report=every_report)
                self.assertTrue((self.dest / "job.json").exists())
                self.assertEqual(list(self.dest.rglob("digest.md")), [])

    def test_a_cut_before_the_gate_and_the_reviews_clears_them(self):
        cut = self.capture.ts("2026-12-22T21:57:32.992215Z").timestamp()
        for path in self.source.rglob("*.md"):
            os.utime(path, (cut + 60, cut + 60) if path.parent.name == "round-3" else (cut - 60, cut - 60))
        self.capture.copy_job(self.source, self.dest, ("gate", 3))
        job = self.copied()
        self.assertEqual((job["stage"], job["gate"], job["reviews"]), ("gate", None, {}))
        self.assertFalse((self.dest / "round-3").exists())

    def test_a_cut_at_needs_info_reads_intake_back(self):
        events = [{"at": "2026-12-22T20:52:42Z", "kind": "advance", "from": "intake", "to": "needs-info", "round": 0},
                  {"at": "2026-12-22T21:00:00Z", "kind": "advance", "from": "needs-info", "to": "intake", "round": 0}]
        (self.source / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
        (self.source / "intake-1.md").write_text("DECISION: NEEDS-INFO\nRISK: low\nSURFACES: ui, security\n"
                                                 "RESCOPED: no\nTYPE: fix\n\n## Summary\n- a question\n")
        cut = self.capture.ts("2026-12-22T20:52:42Z").timestamp()
        for path in self.source.rglob("*.md"):
            os.utime(path, (cut + 60, cut + 60))
        os.utime(self.source / "intake-1.md", (cut - 60, cut - 60))
        self.capture.copy_job(self.source, self.dest, ("needs-info", 0))
        job = self.copied()
        self.assertEqual(job["intake"], {"decision": "NEEDS-INFO", "rescoped": False, "type": "fix", "risk": "low",
                                         "surfaces": ["ui", "security"]})
        self.assertEqual((job["agents"], job["pr"], job["pr_url"], "owners" in job), (None, None, None, False))
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["events.jsonl", "intake-1.md", "job.json"])


class ReadmeLegendsTest(unittest.TestCase):
    def test_each_legend_has_a_line_per_callout(self):
        lines = (SOURCE / "README.md").read_text().splitlines()
        images = [i for i, line in enumerate(lines) if "![" in line or "<img" in line]
        for name, callouts in load_capture().CALLOUTS.items():
            with self.subTest(picture=name):
                start = next((i for i in images if f"screens/{name}.png" in lines[i]), None)
                self.assertIsNotNone(start, f"README.md has no image line for {name}.png")
                end = next((i for i in images if i > start), len(lines))
                legend = [line for line in lines[start:end] if re.match(r"[0-9]+\.", line)]
                self.assertEqual(len(legend), len(callouts), f"{name}: legend lines in README.md, callouts")


class CaptureRunTest(unittest.TestCase):
    """capture.main() on stand-in pictures and a whole --jobs folder, with the browser and exiftool stubbed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.capture = load_capture()
        self.pictures = Path(tmp.name) / "screens"
        self.pictures.mkdir()
        self.before = {f"{name}.png": f"committed {name}".encode() for name in self.capture.SHOTS}
        for name, data in self.before.items():
            (self.pictures / name).write_bytes(data)
        self.jobs = Path(tmp.name) / "jobs"
        for job_id in self.capture.BOARD:
            (self.jobs / job_id).mkdir(parents=True)
            (self.jobs / job_id / "job.json").write_text("{}")
        self.drawn = []

    def draw(self, out, name):
        self.drawn.append(name)
        (out / f"{name}.png").write_bytes(f"drawn {name}".encode())

    def draw_all(self, tmp, jobs, browser, env, out):
        for name in self.capture.SHOTS:
            self.draw(out, name)

    def run_main(self, draw, not_on_path=()):
        """Run main() with draw as its capture. Returns what it raised, or None."""
        def run(args, **kwargs):
            if args[0] == "exiftool":
                shot = Path(args[-1])
                shot.write_bytes(b"stripped " + shot.read_bytes())

        with mock.patch.multiple(self.capture, HERE=self.pictures, build_root=mock.DEFAULT, Browser=mock.DEFAULT,
                                 capture=draw), \
                mock.patch.object(shutil, "which", lambda tool: None if tool in not_on_path else f"/bin/{tool}"), \
                mock.patch.object(subprocess, "run", run), \
                mock.patch.object(sys, "argv", ["capture.py", "--jobs", str(self.jobs)]):
            try:
                self.capture.main()
            except BaseException as e:  # returned, so a test can compare the pictures before it checks the exception
                return e

    def shown(self):
        return {p.name: p.read_bytes() for p in self.pictures.iterdir()}

    def test_a_failed_run_leaves_the_pictures(self):
        failure = RuntimeError("the second shot failed")

        def draw_one_then_fail(tmp, jobs, browser, env, out):
            self.draw(out, self.capture.SHOTS[0])
            raise failure

        raised = self.run_main(draw_one_then_fail)
        self.assertEqual(self.shown(), self.before)
        self.assertIs(raised, failure)

    def test_a_whole_run_replaces_every_picture_with_its_stripped_shot(self):
        self.assertIsNone(self.run_main(self.draw_all))
        self.assertEqual(self.shown(),
                         {f"{name}.png": f"stripped drawn {name}".encode() for name in self.capture.SHOTS})

    def test_a_jobs_folder_that_lacks_one_job(self):
        (self.jobs / JOB / "job.json").unlink()
        raised = self.run_main(self.draw_all)
        self.assertIsInstance(raised, SystemExit)
        self.assertEqual([job_id for job_id in self.capture.BOARD if job_id in str(raised)], [JOB])
        self.assertEqual(self.drawn, [])

    def test_a_tool_that_is_not_on_path(self):
        for tool in ("agent-browser", "exiftool"):
            with self.subTest(tool=tool):
                raised = self.run_main(self.draw_all, not_on_path=(tool,))
                self.assertIsInstance(raised, SystemExit)
                self.assertEqual(str(raised), f"{tool} is not on PATH")
                self.assertEqual(self.drawn, [])


class CaptureArgsTest(unittest.TestCase):
    def run_capture(self, *args):
        return subprocess.run([sys.executable, str(SCREENS / "capture.py"), *args], capture_output=True, text=True)

    def test_no_jobs_argument(self):
        res = self.run_capture()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("--jobs", res.stderr)

    def test_a_jobs_folder_without_the_boards_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = self.run_capture("--jobs", tmp)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("lacks these jobs: 163-IMP-3-the-recheck-agent", res.stderr)

    def test_a_jobs_folder_with_only_one_of_the_boards_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(SCREENS / "jobs" / JOB, Path(tmp) / JOB)
            res = self.run_capture("--jobs", tmp)
        self.assertNotEqual(res.returncode, 0)
        board = load_capture().BOARD
        self.assertIn(JOB, board)
        self.assertEqual([job_id for job_id in board if job_id not in res.stderr], [JOB])


if __name__ == "__main__":
    unittest.main()
