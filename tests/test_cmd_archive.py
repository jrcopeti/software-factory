"""Tests of the `job archive` and `job unarchive` commands: the archived field, its events and the refusals."""

import json
import unittest
from datetime import datetime, timedelta, timezone

from tests.harness import Env

A, B, C = "001-a", "002-b", "003-c"
ENDED = "2026-01-02T03:04:05Z"


def days_ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


class ArchiveEnv(Env):

    def finished(self, job_id, issue=1, stage="merged", ended=ENDED, **fields):
        return self.write_job(job_id, issue=issue, stage=stage, round=1, ended=ended, **fields)

    def events(self, job_id):
        path = self.job_dir(job_id) / "events.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def ok(self, *args):
        res = self.job(*args)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.splitlines()

    def refused(self, *args):
        res = self.job(*args)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        return res.stderr

    def assert_archived(self, job_id):
        state = self.job_state(job_id)
        self.assertRegex(state["archived"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.events(job_id)[-1], {"at": state["archived"], "kind": "archive"})


class ArchiveTest(ArchiveEnv):

    def test_archive_a_job_by_id(self):
        self.finished(A)
        self.assertEqual(self.ok("archive", A), [f"{A}: archived", "1 job archived"])
        self.assert_archived(A)
        state = self.job_state(A)
        self.assertEqual((state["stage"], state["ended"]), ("merged", ENDED))

    def test_archive_a_job_by_issue_number(self):
        self.finished(A, issue=7)
        self.assertEqual(self.ok("archive", "7"), [f"{A}: archived", "1 job archived"])
        self.assert_archived(A)

    def test_archive_a_job_by_step_name(self):
        self.add_issue(8, "DSB-8-The job archive command")
        self.finished(A, issue=8)
        self.assertEqual(self.ok("archive", "dsb-8"), [f"{A}: archived", "1 job archived"])
        self.assert_archived(A)

    def test_archive_several_named_jobs(self):
        self.finished(A, issue=1)
        self.finished(B, issue=2, stage="rejected")
        self.assertEqual(self.ok("archive", A, B), [f"{A}: archived", f"{B}: archived", "2 jobs archived"])
        self.assert_archived(A)
        self.assert_archived(B)

    def test_archive_all_leaves_an_unfinished_job(self):
        self.finished(A, issue=1)
        self.finished(B, issue=2)
        self.write_job(C, issue=3, stage="review", round=1)
        before = self.job_bytes(C)
        self.assertEqual(self.ok("archive", "--all"), [f"{A}: archived", f"{B}: archived", "2 jobs archived"])
        self.assert_archived(A)
        self.assert_archived(B)
        self.assertEqual(self.job_bytes(C), before)
        self.assertEqual(self.events(C), [])

    def test_archive_all_skips_an_archived_job(self):
        self.finished(A, archived="2026-02-01T00:00:00Z")
        before = self.job_bytes(A)
        self.assertEqual(self.ok("archive", "--all"), ["0 jobs archived"])
        self.assertEqual(self.job_bytes(A), before)

    def test_older_than_archives_only_jobs_ended_before_the_limit(self):
        self.finished(A, issue=1, ended=days_ago(40))
        self.finished(B, issue=2, ended=days_ago(20))
        self.finished(C, issue=3, ended=None)
        before = {j: self.job_bytes(j) for j in (B, C)}
        self.assertEqual(self.ok("archive", "--older-than", "30"), [f"{A}: archived", "1 job archived"])
        self.assert_archived(A)
        self.assertEqual({j: self.job_bytes(j) for j in (B, C)}, before)

    def test_older_than_leaves_a_job_whose_ended_does_not_parse(self):
        self.finished(A, issue=1, ended=days_ago(40))
        self.finished(B, issue=2, ended="garbage")
        before = self.job_bytes(B)
        self.assertEqual(self.ok("archive", "--older-than", "30"), [f"{A}: archived", "1 job archived"])
        self.assert_archived(A)
        self.assertEqual(self.job_bytes(B), before)
        self.assertEqual(self.events(B), [])

    def test_older_than_zero_archives_every_job_with_an_ended_time(self):
        self.finished(A, issue=1, ended=days_ago(1))
        self.finished(B, issue=2, ended=None)
        self.assertEqual(self.ok("archive", "--older-than", "0"), [f"{A}: archived", "1 job archived"])
        self.assertNotIn("archived", self.job_state(B))

    def test_older_than_takes_a_day_count_of_any_length(self):
        self.finished(A, issue=1, ended="0001-01-01T00:00:00Z")
        self.finished(B, issue=2, ended=days_ago(40))
        before = {j: self.job_bytes(j) for j in (A, B)}
        for value in ("1" + "0" * 12, "9" * 5000):
            with self.subTest(digits=len(value)):
                self.assertEqual(self.ok("archive", "--older-than", value), ["0 jobs archived"])
                self.assertEqual({j: self.job_bytes(j) for j in (A, B)}, before)
        self.assertEqual(self.ok("archive", "--older-than", "0" * 5000 + "30"),
                         [f"{A}: archived", f"{B}: archived", "2 jobs archived"])

    def test_older_than_refuses_a_bad_day_count(self):
        self.finished(A, issue=1)
        self.finished(B, issue=2, ended=days_ago(40))
        before = {j: self.job_bytes(j) for j in (A, B)}
        for value in ("-1", "1.5", "abc", "", "\u0663"):
            with self.subTest(value=value):
                err = self.refused("archive", "--older-than", value)
                self.assertIn(repr(value), err)
                self.assertIn("a whole number of days, 0 or more", err)
                self.assertEqual({j: self.job_bytes(j) for j in (A, B)}, before)
                self.assertEqual(self.events(A) + self.events(B), [])

    def test_an_unfinished_job_is_refused(self):
        self.write_job(A, stage="build", round=1)
        before = self.job_bytes(A)
        for cmd in ("archive", "unarchive"):
            with self.subTest(cmd=cmd):
                err = self.refused(cmd, A)
                self.assertIn(f"{A} is in build", err)
                self.assertEqual(self.job_bytes(A), before)
                self.assertNotIn("archived", self.job_state(A))
                self.assertEqual(self.events(A), [])

    def test_an_unfinished_job_refuses_the_whole_run(self):
        self.finished(A, issue=1)
        self.write_job(B, issue=2, stage="build", round=1)
        before = {j: self.job_bytes(j) for j in (A, B)}
        err = self.refused("archive", A, B)
        self.assertIn(f"{B} is in build", err)
        self.assertEqual({j: self.job_bytes(j) for j in (A, B)}, before)
        self.assertEqual(self.events(A) + self.events(B), [])

    def test_a_job_named_twice_is_archived_once(self):
        self.finished(A, issue=7)
        self.assertEqual(self.ok("archive", A, "7", A), [f"{A}: archived", "1 job archived"])
        self.assertEqual(len(self.events(A)), 1)

    def test_a_failed_event_append_leaves_the_job_unchanged(self):
        self.finished(A)
        before = self.job_bytes(A)
        (self.job_dir(A) / "events.jsonl").mkdir()
        self.assertIn("could not log the change to events.jsonl", self.refused("archive", A))
        self.assertEqual(self.job_bytes(A), before)
        self.assertFalse((self.job_dir(A) / "job.tmp").exists())

    def test_an_archived_job_is_skipped(self):
        self.finished(A, issue=1, archived="2026-02-01T00:00:00Z")
        self.finished(B, issue=2)
        before = self.job_bytes(A)
        self.assertEqual(self.ok("archive", A, B),
                         [f"{A} is already archived: skipped", f"{B}: archived", "1 job archived"])
        self.assertEqual(self.job_bytes(A), before)
        self.assertEqual(self.events(A), [])

    def test_unarchiving_a_job_not_archived_is_skipped(self):
        self.finished(A)
        before = self.job_bytes(A)
        self.assertEqual(self.ok("unarchive", A), [f"{A} is already not archived: skipped", "0 jobs unarchived"])
        self.assertEqual(self.job_bytes(A), before)

    def test_unarchive_removes_the_field_and_logs_it(self):
        self.finished(A)
        self.ok("archive", A)
        archived = self.job_state(A)
        self.assertEqual(self.ok("unarchive", A), [f"{A}: unarchived", "1 job unarchived"])
        state = self.job_state(A)
        self.assertNotIn("archived", state)
        del archived["archived"]
        self.assertEqual(state, {**archived, "kept": True})
        archive, unarchive = self.events(A)
        self.assertEqual(archive["kind"], "archive")
        self.assertEqual(unarchive["kind"], "unarchive")
        self.assertRegex(unarchive["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(set(unarchive), {"at", "kind"})

    def test_the_event_appends_to_an_existing_log(self):
        self.finished(A)
        line = {"at": "2026-01-01T00:00:00.000000Z", "kind": "advance", "from": "approved", "to": "merged", "round": 1}
        (self.job_dir(A) / "events.jsonl").write_text(json.dumps(line) + "\n")
        self.ok("archive", A)
        self.assertEqual(self.events(A)[0], line)
        self.assertEqual(len(self.events(A)), 2)
        self.assert_archived(A)

    def test_summary_is_the_same_after_an_archive(self):
        self.finished(A, issue=1, started="2026-01-01T00:00:00Z")
        self.finished(B, issue=2, stage="rejected", started="2026-01-01T12:00:00Z")
        before = self.ok("summary")
        self.ok("archive", "--all")
        self.assertEqual(self.ok("summary"), before)

    def test_bad_arguments_print_the_usage(self):
        self.finished(A)
        before = self.job_bytes(A)
        for args in (["archive"], ["archive", "--all", A], ["archive", A, "--all"], ["archive", "--older-than"],
                     ["archive", "--older-than", "1", "2"], ["archive", "--older-than", "1", A],
                     ["archive", "--all", "--older-than", "1"], ["archive", "--older-than", "--all"],
                     ["unarchive"], ["unarchive", "--all"]):
            with self.subTest(args=args):
                self.assertIn("bad arguments", self.refused(*args))
                self.assertEqual(self.job_bytes(A), before)

    def test_usage_lists_the_commands(self):
        usage = "\n".join(self.ok("--help"))
        for line in ("job archive <job>...", "job archive --all", "job archive --older-than <days>",
                     "job archive --auto", "job unarchive <job>..."):
            self.assertIn(line, usage)

    def test_unarchive_marks_the_job_kept(self):
        self.finished(A)
        self.ok("archive", A)
        self.ok("unarchive", A)
        self.assertIs(self.job_state(A)["kept"], True)

    def test_every_manual_archive_removes_kept(self):
        for args in (["archive", A], ["archive", "--all"], ["archive", "--older-than", "1"]):
            with self.subTest(args=args):
                self.finished(A, ended=days_ago(10), kept=True)
                self.assertEqual(self.ok(*args), [f"{A}: archived", "1 job archived"])
                self.assert_archived(A)
                self.assertNotIn("kept", self.job_state(A))

    def test_skipping_a_kept_job_leaves_kept(self):
        self.finished(A, kept=True)
        before = self.job_bytes(A)
        self.assertEqual(self.ok("unarchive", A), [f"{A} is already not archived: skipped", "0 jobs unarchived"])
        self.assertEqual(self.job_bytes(A), before)


class ArchiveAutoTest(ArchiveEnv):

    def auto_days(self, days):
        self.set_config(dashboard={"pr_state_cache_seconds": 60, "archive_after_days": days})

    def test_a_missing_key_or_zero_archives_nothing_and_prints_nothing(self):
        for dashboard in ({"pr_state_cache_seconds": 60}, {"pr_state_cache_seconds": 60, "archive_after_days": 0},
                          None):
            with self.subTest(dashboard=dashboard):
                self.set_config(dashboard=dashboard)
                self.finished(A, ended=days_ago(400))
                before = self.job_bytes(A)
                self.assertEqual(self.ok("archive", "--auto"), [])
                self.assertEqual(self.job_bytes(A), before)
                self.assertEqual(self.events(A), [])

    def test_archives_only_jobs_ended_before_the_limit(self):
        self.auto_days(7)
        self.finished(A, issue=1, ended=days_ago(8))
        self.finished(B, issue=2, ended=days_ago(6))
        before = self.job_bytes(B)
        self.assertEqual(self.ok("archive", "--auto"), ["1 job archived"])
        self.assert_archived(A)
        self.assertEqual(self.job_bytes(B), before)
        self.assertEqual(self.events(B), [])

    def test_prints_the_count_when_nothing_is_old_enough(self):
        self.auto_days(7)
        self.finished(A, ended=days_ago(6))
        self.assertEqual(self.ok("archive", "--auto"), ["0 jobs archived"])

    def test_archives_several_jobs_with_one_count_line(self):
        self.auto_days(7)
        self.finished(A, issue=1, ended=days_ago(8))
        self.finished(B, issue=2, stage="rejected", ended=days_ago(30))
        self.assertEqual(self.ok("archive", "--auto"), ["2 jobs archived"])
        self.assert_archived(A)
        self.assert_archived(B)

    def test_a_rejected_job_older_than_the_limit_is_archived(self):
        self.auto_days(7)
        self.finished(A, stage="rejected", ended=days_ago(8))
        self.assertEqual(self.ok("archive", "--auto"), ["1 job archived"])
        self.assert_archived(A)

    def test_a_kept_job_is_left(self):
        self.auto_days(7)
        self.finished(A, ended=days_ago(30), kept=True)
        before = self.job_bytes(A)
        self.assertEqual(self.ok("archive", "--auto"), ["0 jobs archived"])
        self.assertEqual(self.job_bytes(A), before)

    def test_an_unfinished_job_is_left(self):
        self.auto_days(7)
        self.write_job(A, stage="review", round=1, ended=days_ago(30))
        before = self.job_bytes(A)
        self.assertEqual(self.ok("archive", "--auto"), ["0 jobs archived"])
        self.assertEqual(self.job_bytes(A), before)
        self.assertEqual(self.events(A), [])

    def test_an_archived_job_or_one_without_an_ended_time_is_left(self):
        self.auto_days(7)
        self.finished(A, issue=1, ended=days_ago(30), archived="2026-02-01T00:00:00Z")
        self.finished(B, issue=2, ended=None)
        self.finished(C, issue=3, ended="garbage")
        before = {j: self.job_bytes(j) for j in (A, B, C)}
        self.assertEqual(self.ok("archive", "--auto"), ["0 jobs archived"])
        self.assertEqual({j: self.job_bytes(j) for j in (A, B, C)}, before)

    def test_an_unarchived_job_stays_out_of_auto(self):
        self.auto_days(7)
        self.finished(A, ended=days_ago(30))
        self.assertEqual(self.ok("archive", "--auto"), ["1 job archived"])
        self.ok("unarchive", A)
        self.assertEqual(self.ok("archive", "--auto"), ["0 jobs archived"])
        state = self.job_state(A)
        self.assertIs(state["kept"], True)
        self.assertNotIn("archived", state)
        self.assertEqual([e["kind"] for e in self.events(A)], ["archive", "unarchive"])

    def test_a_bad_value_is_refused(self):
        self.finished(A, issue=1, ended=days_ago(30))
        self.write_job(B, issue=2, stage="review", round=1)
        before = {j: self.job_bytes(j) for j in (A, B)}
        for value in (True, False, -1, "7", 1.5, 7.0, None, [7]):
            with self.subTest(value=value):
                self.auto_days(value)
                err = self.refused("archive", "--auto")
                self.assertIn("dashboard.archive_after_days", err)
                self.assertIn("a whole number of days, 0 or more (0 turns auto-archive off), in factory/config.json",
                              err)
                self.assertEqual({j: self.job_bytes(j) for j in (A, B)}, before)
                self.assertEqual(self.events(A), [])

    def test_auto_takes_no_other_argument(self):
        self.auto_days(7)
        self.finished(A, ended=days_ago(30))
        before = self.job_bytes(A)
        for args in (["archive", "--auto", A], ["archive", "--auto", "--all"], ["unarchive", "--auto"]):
            with self.subTest(args=args):
                self.assertIn("bad arguments", self.refused(*args))
                self.assertEqual(self.job_bytes(A), before)


if __name__ == "__main__":
    unittest.main()
