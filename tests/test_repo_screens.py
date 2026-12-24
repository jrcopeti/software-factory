"""The README's demo jobs in docs/assets/screens/jobs/: only reports, scrubbed, each in the state its events end in,
and each set-back card showing the real time from its job's start to its cut."""

import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
SCREENS = SOURCE / "docs" / "assets" / "screens"
DONE = ("merged", "rejected")
HOME = re.compile(r"/(?:Users|home)/")
NUMBERED = re.compile(r"(?:round|decision)-([0-9]+)(?:\.md)?")


def load_capture():
    spec = importlib.util.spec_from_file_location("screens_capture", SCREENS / "capture.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ts(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def events_of(folder):
    return [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines() if line.strip()]


def job_problems(folder, shifted_started, clock):
    """One line per way the demo job in folder breaks requirement 12 of the screenshots spec."""
    name = folder.name
    problems = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if path.is_dir() and path.name == "pr-tour":
            problems.append(f"{name}: has a pr-tour/ folder")
        elif path.is_file() and rel not in ("job.json", "events.jsonl") and path.suffix != ".md":
            problems.append(f"{name}: {rel} is not job.json, events.jsonl or a .md file")
        if path.is_file() and HOME.search(path.read_text(errors="replace")):
            problems.append(f"{name}: {rel} holds a home path")
        if path.name == "spec.md" and "## Brain context" in path.read_text().splitlines():
            problems.append(f"{name}: {rel} has a Brain context section")
    job = json.loads((folder / "job.json").read_text())
    events = events_of(folder)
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
        shown = ts(clock) - ts(shifted_started(job, events, clock))
        real = ts(last["at"]) - ts(job["started"])
        if shown != real:
            problems.append(f"{name}: the card shows {shown} at the clock, the job took {real} to its cut")
    return problems


def problems(jobs_dir, shifted_started, clock):
    return [p for folder in sorted(jobs_dir.iterdir()) if folder.is_dir()
            for p in job_problems(folder, shifted_started, clock)]


class DemoJobsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture = load_capture()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.jobs = Path(tmp.name) / "jobs"
        shutil.copytree(SCREENS / "jobs", self.jobs)

    def check(self, jobs=None, shifted=None):
        return problems(jobs or self.jobs, shifted or self.capture.shifted_started, self.capture.CLOCK)

    def edit_job(self, job_id, **fields):
        path = self.jobs / job_id / "job.json"
        job = json.loads(path.read_text())
        job.update(fields)
        path.write_text(json.dumps(job))

    def test_the_demo_jobs_have_no_problem(self):
        self.assertEqual(problems(SCREENS / "jobs", self.capture.shifted_started, self.capture.CLOCK), [])

    def test_the_copy_starts_clean(self):
        self.assertEqual(self.check(), [])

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

    def test_a_home_path(self):
        path = self.jobs / "155-MUT-7a-remove-a-reviewer" / "round-1" / "review-code.md"
        path.write_text(path.read_text() + "\nSee /" + "Users/demo/notes.\n")
        self.assertEqual(self.check(), ["155-MUT-7a-remove-a-reviewer: round-1/review-code.md holds a home path"])

    def test_a_brain_context_section(self):
        path = self.jobs / "160-DSB-13-light-mode" / "spec.md"
        path.write_text(path.read_text() + "\n## Brain context\n- a note\n")
        self.assertEqual(self.check(), ["160-DSB-13-light-mode: spec.md has a Brain context section"])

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
        def unshifted(job, events, clock):
            return job["started"]
        found = self.check(shifted=unshifted)
        self.assertEqual(len(found), 8, found)
        self.assertTrue(all("the card shows" in p for p in found), found)

    def test_shifted_started_leaves_a_finished_job(self):
        job = json.loads((SCREENS / "jobs" / "159-DSB-11-archive-and-unarchive" / "job.json").read_text())
        events = events_of(SCREENS / "jobs" / "159-DSB-11-archive-and-unarchive")
        self.assertEqual(self.capture.shifted_started(job, events, self.capture.CLOCK), job["started"])

    def test_shifted_started_gives_the_time_to_the_cut(self):
        job = {"stage": "build", "started": "2026-12-24T01:04:17Z"}
        events = [{"kind": "advance", "at": "2026-12-24T02:04:42.279206Z", "to": "build", "round": 3},
                  {"kind": "checks", "at": "2026-12-24T02:05:00Z"}]
        self.assertEqual(self.capture.shifted_started(job, events, "2026-12-24T16:00:00Z"),
                         "2026-12-24T14:59:34.720794Z")


if __name__ == "__main__":
    unittest.main()
