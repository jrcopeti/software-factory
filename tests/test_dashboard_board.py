"""factory/lib/board.py's board(), on the dashboard fixture jobs and on small jobs in a temp folder."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests.harness import SOURCE

sys.path.insert(0, str(SOURCE / "factory"))
from lib.board import MAX_ROUNDS, board

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
COLUMN_OF = {"intake": "Intake", "needs-info": "Intake", "spec": "Spec", "build": "Build", "prose": "Build",
             "gate": "Build", "review": "Review", "approve": "Approve", "approved": "Owner", "needs-human": "Owner",
             "merged": "Done", "rejected": "Done"}


class FixtureBoardTest(unittest.TestCase):
    def setUp(self):
        self.result = board(FIXTURES)
        self.jobs = {j["id"]: j for j in self.result["jobs"]}

    def test_each_fixture_job_is_in_the_column_of_its_stage(self):
        self.assertEqual(set(self.result), {"repo", "problems", "columns", "jobs"})
        self.assertEqual(len(self.result["jobs"]), 11)
        self.assertEqual(self.result["problems"], [])
        self.assertEqual([c["label"] for c in self.result["columns"]],
                         ["Intake", "Spec", "Build", "Review", "Approve", "Owner", "Done"])
        for job in self.result["jobs"]:
            with self.subTest(job=job["id"]):
                self.assertEqual(job["column"], COLUMN_OF[job["stage"]])
                column = next(c for c in self.result["columns"] if c["label"] == job["column"])
                self.assertIn(job["id"], column["jobs"])
        self.assertEqual(sum(len(c["jobs"]) for c in self.result["columns"]), 11)

    def test_columns_list_jobs_newest_first(self):
        columns = {c["label"]: c for c in self.result["columns"]}
        self.assertEqual(columns["Intake"]["jobs"], ["002-needs-info", "001-intake"])
        self.assertEqual(columns["Build"]["jobs"], ["005-prose", "004-build"])
        self.assertEqual(columns["Owner"]["cls"], "human")
        self.assertEqual(columns["Done"]["cls"], "merged-col")
        self.assertEqual(columns["Spec"]["cls"], "")

    def test_live_is_true_for_the_seven_live_stages_only(self):
        live = {"intake", "spec", "build", "prose", "gate", "review", "approve"}
        for job in self.result["jobs"]:
            with self.subTest(job=job["id"]):
                self.assertEqual(job["live"], job["stage"] in live)

    def test_flags_and_owner(self):
        self.assertEqual({i: (j["flag"], j["owner"]) for i, j in self.jobs.items() if j["flag"]},
                         {"002-needs-info": ("asked author", False), "008-approved": ("MERGE IT", True),
                          "009-needs-human": ("your call", True), "011-rejected": ("rejected", False)})
        self.assertTrue(self.jobs["006-review"]["live"])
        self.assertFalse(self.jobs["010-merged"]["live"])

    def test_approve_job_draws_all_seven_reviewers(self):
        rounds = self.jobs["007-approve"]["rounds"]
        self.assertEqual(len(rounds), 1)
        self.assertEqual(rounds[0]["gate"], "PASS")
        self.assertEqual(list(rounds[0]["reviews"]),
                         ["code", "spec", "adversarial", "mutant", "security", "ux", "ui"])
        self.assertEqual(set(rounds[0]["reviews"].values()), {"PASS"})

    def test_fixture_resolvers(self):
        self.assertEqual(self.jobs["008-approved"]["resolvers"], [
            {"n": 1, "state": "PASS", "label": "RESOLVED 1a2b3c4", "title": "RESOLVED 1a2b3c4"},
            {"n": 2, "state": "bad", "label": "RESOLVE: BLOCKED",
             "title": "BLOCKED: the rebase has a conflict in a docs file"}])

    def test_fixture_repo_falls_back_to_empty(self):
        self.assertEqual(self.result["repo"], "")


class TempBoardTest(unittest.TestCase):
    """Small jobs written in a temp folder laid out as factory/jobs/."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.factory = Path(tmp.name) / "factory"
        self.jobs_dir = self.factory / "jobs"
        self.jobs_dir.mkdir(parents=True)

    def job(self, id, files=None, **fields):
        folder = self.jobs_dir / id
        folder.mkdir()
        data = {"id": id, "title": f"Job {id}", "stage": "build", "round": 0, "issue": 1, **fields}
        (folder / "job.json").write_text(json.dumps(data))
        for name, text in (files or {}).items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(text if isinstance(text, bytes) else text.encode())

    def entry(self, id):
        return next(j for j in board(self.jobs_dir)["jobs"] if j["id"] == id)

    def test_missing_jobs_dir_gives_no_jobs(self):
        result = board(self.factory / "nope")
        self.assertEqual((result["jobs"], result["problems"]), ([], []))
        self.assertEqual([c["jobs"] for c in result["columns"]], [[]] * 7)

    def test_folder_without_job_json_and_plain_file_are_skipped(self):
        (self.jobs_dir / "000-empty").mkdir()
        (self.jobs_dir / "notes.txt").write_text("x")
        self.job("001-a")
        result = board(self.jobs_dir)
        self.assertEqual([j["id"] for j in result["jobs"]], ["001-a"])
        self.assertEqual(result["problems"], [])

    def test_job_fields(self):
        self.job("001-a", stage="review", issue_url="https://example.invalid/o/r/issues/1", pr=3,
                 pr_url="https://example.invalid/o/r/pull/3", started="2026-01-01T00:00:00Z",
                 intake={"risk": "high"}, cost_usd=1.25)
        self.job("002-b", stage="spec", intake=None)
        a, b = self.entry("001-a"), self.entry("002-b")
        self.assertEqual({k: a[k] for k in ("id", "title", "stage", "issue", "pr", "started", "ended", "column")},
                         {"id": "001-a", "title": "Job 001-a", "stage": "review", "issue": 1, "pr": 3,
                          "started": "2026-01-01T00:00:00Z", "ended": None, "column": "Review"})
        self.assertEqual((a["risk"], a["cost"]), ("high", 1.25))
        self.assertEqual((b["risk"], b["cost"], b["pr_url"], b["brain"]), (None, 0.0, None, None))

    def test_brain_line(self):
        self.job("001-a", brain={"commit": "abcdef0123", "files": ["x.md"], "added": ["n.md"]})
        self.job("002-b", brain={"commit": "1234567890", "files": ["x.md"]})
        self.job("003-c", brain={"files": ["x.md"]})
        self.assertEqual(self.entry("001-a")["brain"],
                         {"line": "brain @ abcdef0, 2 files used", "paths": ["x.md", "n.md"]})
        self.assertEqual(self.entry("002-b")["brain"]["line"], "brain @ 1234567, 1 file used")
        self.assertIsNone(self.entry("003-c")["brain"])

    def test_brain_line_with_no_files(self):
        self.job("001-a", brain={"commit": "abcdef0123"})
        self.assertEqual(self.entry("001-a")["brain"], {"line": "brain @ abcdef0, 0 files used", "paths": []})

    def gated(self, id, review_files, gate="GATE: PASS", n=1, **fields):
        """A job whose round n has the gate line and a review-<r>.md per entry of review_files."""
        files = {f"round-{n}/checks.md": gate + "\nCOMMIT: abc\n"}
        files.update({f"round-{n}/review-{r}.md": text for r, text in review_files.items()})
        fields.setdefault("agents", {"reviewers": {"code": "m", "spec": "m", "adversarial": "m"}})
        self.job(id, files, round=n, **fields)

    def test_review_verdicts_in_the_current_round(self):
        self.gated("001-a", {"code": "VERDICT: PASS\n", "spec": "VERDICT: CHANGES\n"}, stage="review")
        self.assertEqual(self.entry("001-a")["rounds"], [
            {"n": 1, "current": True, "gate": "PASS",
             "reviews": {"code": "PASS", "spec": "CHANGES", "adversarial": "pending"}}])

    def test_invalid_reviews(self):
        self.gated("001-a", {"code": "looks fine\n", "spec": "GATE: PASS\n", "adversarial": "VERDICT: FAIL\n"},
                   stage="review")
        self.assertEqual(self.entry("001-a")["rounds"][0]["reviews"],
                         {"code": "invalid", "spec": "invalid", "adversarial": "invalid"})

    def test_pending_review_is_left_out_of_an_earlier_round(self):
        self.job("001-a", {"round-1/checks.md": "GATE: PASS\n", "round-1/review-code.md": "VERDICT: CHANGES\n"},
                 round=2, agents={"reviewers": {"code": "m", "spec": "m", "adversarial": "m"}})
        rounds = self.entry("001-a")["rounds"]
        self.assertEqual(rounds[0], {"n": 1, "current": False, "gate": "PASS", "reviews": {"code": "CHANGES"}})
        self.assertEqual(rounds[1], {"n": 2, "current": True, "gate": "pending", "reviews": {}})

    def test_later_round_draws_only_the_picked_reviewers(self):
        self.gated("001-a", {"spec": "VERDICT: PASS\n"}, n=2, stage="review", reviews={"spec": {}, "code": {}})
        self.assertEqual(self.entry("001-a")["rounds"][1]["reviews"], {"code": "pending", "spec": "PASS"})

    def test_unpicked_stage_draws_every_routed_reviewer(self):
        self.gated("001-a", {"spec": "VERDICT: PASS\n"}, stage="gate", reviews={"spec": {}})
        self.assertEqual(list(self.entry("001-a")["rounds"][0]["reviews"]), ["code", "spec", "adversarial"])

    def test_earlier_round_in_a_picked_stage_keeps_every_routed_report(self):
        self.job("001-a", {"round-1/checks.md": "GATE: PASS\n", "round-1/review-code.md": "VERDICT: CHANGES\n"},
                 stage="review", round=2, reviews={"spec": {}},
                 agents={"reviewers": {"code": "m", "spec": "m", "adversarial": "m"}})
        self.assertEqual(self.entry("001-a")["rounds"][0]["reviews"], {"code": "CHANGES"})

    def test_owner_and_done_stages_draw_only_the_picked_reviewers(self):
        for i, stage in enumerate(("approve", "approved", "needs-human", "merged")):
            self.gated(f"00{i}-{stage}", {"spec": "VERDICT: PASS\n"}, stage=stage, reviews={"spec": {}})
            with self.subTest(stage=stage):
                self.assertEqual(self.entry(f"00{i}-{stage}")["rounds"][0]["reviews"], {"spec": "PASS"})

    def test_undecodable_or_unreadable_review_files_are_invalid(self):
        self.gated("001-a", {"code": b"VERDICT: PASS\n\xe2\x80", "spec": b"\xff"}, stage="review")
        (self.jobs_dir / "001-a" / "round-1" / "review-adversarial.md").mkdir()
        self.assertEqual(self.entry("001-a")["rounds"][0]["reviews"],
                         {"code": "invalid", "spec": "invalid", "adversarial": "invalid"})

    def test_gate_line_with_bad_bytes_or_an_unreadable_checks_md(self):
        for id, content in (("001-later", b"GATE: PASS\n\xff"), ("002-first", b"\xffGATE: PASS\n"), ("003-dir", None)):
            self.gated(id, {"code": "VERDICT: PASS\n"}, stage="build")
            checks = self.jobs_dir / id / "round-1" / "checks.md"
            checks.unlink()
            checks.mkdir() if content is None else checks.write_bytes(content)
        self.assertEqual(self.entry("001-later")["rounds"][0]["reviews"]["code"], "PASS")
        self.assertEqual([self.entry(i)["rounds"][0]["gate"] for i in ("001-later", "002-first", "003-dir")],
                         ["PASS", "invalid", "invalid"])

    def test_badges_and_resolvers_with_bad_bytes_or_an_unreadable_file(self):
        self.job("001-a", stage="approved", resolver_bases=["a", "b"], small_conflict={"round": 1},
                 files={"build.md": b"STATUS: READY\n\xff", "resolver-1.md": b"RESOLVED abc1234\n\xe2\x80"})
        self.job("002-b", stage="approved", resolver_bases=["a"])
        (self.jobs_dir / "001-a" / "prose.md").mkdir()
        (self.jobs_dir / "001-a" / "resolver-2.md").mkdir()
        (self.jobs_dir / "002-b" / "build.md").mkdir()
        (self.jobs_dir / "002-b" / "resolver-1.md").mkdir()
        a, b = self.entry("001-a"), self.entry("002-b")
        self.assertEqual(a["builder"], {"label": "builder", "state": "PASS", "title": "STATUS: READY"})
        self.assertEqual(a["prose"], {"label": "prose", "state": "bad", "title": "prose.md empty"})
        self.assertEqual(a["resolvers"], [
            {"n": 1, "state": "PASS", "label": "RESOLVED abc1234", "title": "RESOLVED abc1234"},
            {"n": 2, "state": "bad", "label": "resolver report empty", "title": "resolver report empty"}])
        self.assertEqual(b["builder"], {"label": "builder", "state": "bad", "title": "build.md empty"})
        self.assertEqual(b["resolvers"],
                         [{"n": 1, "state": "bad", "label": "resolver report empty", "title": "resolver report empty"}])

    def test_job_without_reviewers_draws_no_one(self):
        self.gated("001-a", {}, stage="review", agents=None)
        self.assertEqual(self.entry("001-a")["rounds"][0]["reviews"], {})

    def test_gate_verdicts(self):
        self.gated("001-a", {"code": "VERDICT: PASS\n"}, gate="GATE: FAIL", stage="build")
        self.job("002-b", round=1)
        self.gated("003-c", {"code": "VERDICT: PASS\n"}, gate="checks ran", stage="build")
        self.gated("004-d", {}, gate="VERDICT: CHANGES", stage="build")
        self.assertEqual(self.entry("001-a")["rounds"][0], {"n": 1, "current": True, "gate": "FAIL", "reviews": {}})
        self.assertEqual(self.entry("002-b")["rounds"][0]["gate"], "pending")
        self.assertEqual(self.entry("003-c")["rounds"][0], {"n": 1, "current": True, "gate": "invalid", "reviews": {}})
        self.assertEqual(self.entry("004-d")["rounds"][0]["gate"], "CHANGES")

    def test_stage_badges(self):
        self.job("001-run", stage="build", files={"build.md": "STATUS: READY\n"})
        self.job("002-none", stage="spec")
        self.job("003-ready", stage="review", files={"build.md": "STATUS: READY\n", "prose.md": "STATUS: BLOCKED\n"})
        self.job("004-empty", stage="review", files={"build.md": "\nmore\n"})
        self.job("006-extra", stage="review", files={"build.md": "STATUS: READY now\n"})
        self.job("005-prose", stage="prose")
        self.assertEqual(self.entry("001-run")["builder"],
                         {"label": "builder", "state": "run", "title": "builder working"})
        self.assertEqual((self.entry("002-none")["builder"], self.entry("002-none")["prose"]), (None, None))
        self.assertEqual(self.entry("003-ready")["builder"],
                         {"label": "builder", "state": "PASS", "title": "STATUS: READY"})
        self.assertEqual(self.entry("003-ready")["prose"],
                         {"label": "prose", "state": "bad", "title": "STATUS: BLOCKED"})
        self.assertEqual(self.entry("006-extra")["builder"],
                         {"label": "builder", "state": "bad", "title": "STATUS: READY now"})
        self.assertEqual(self.entry("004-empty")["builder"],
                         {"label": "builder", "state": "bad", "title": "build.md empty"})
        self.assertEqual(self.entry("005-prose")["prose"], {"label": "prose", "state": "run", "title": "prose working"})

    def test_resolvers(self):
        self.job("001-a", stage="approved", resolver_bases=["a", "b", "c", "d"], small_conflict={"round": 1},
                 files={"resolver-1.md": "RESOLVED abc1234\n", "resolver-2.md": "BLOCKED: no\n",
                        "resolver-3.md": "\n"})
        self.job("002-b", stage="approved", resolver_bases=["a", "b"], files={"resolver-2.md": "RESOLVEDX\n"})
        self.assertEqual(self.entry("001-a")["resolvers"], [
            {"n": 1, "state": "PASS", "label": "RESOLVED abc1234", "title": "RESOLVED abc1234"},
            {"n": 2, "state": "bad", "label": "RESOLVE: BLOCKED", "title": "BLOCKED: no"},
            {"n": 3, "state": "bad", "label": "resolver report empty", "title": "resolver report empty"},
            {"n": 4, "state": "run", "label": "resolver", "title": "resolver working"}])
        self.assertEqual(self.entry("002-b")["resolvers"],
                         [{"n": 2, "state": "bad", "label": "RESOLVEDX", "title": "RESOLVEDX"}])

    def test_unknown_stage_is_a_problem_and_in_no_column(self):
        self.job("001-a", stage="limbo")
        result = board(self.jobs_dir)
        self.assertEqual(result["problems"], ['Job 001-a has unknown stage "limbo"'])
        self.assertEqual([c["jobs"] for c in result["columns"]], [[]] * 7)
        self.assertEqual([(j["id"], j["column"]) for j in result["jobs"]], [("001-a", None)])

    def bad_folder_problem(self, name):
        """The one problem line from board() with job folder `name` beside a good job, which is still drawn."""
        self.job("001-good")
        result = board(self.jobs_dir)
        self.assertEqual([j["id"] for j in result["jobs"]], ["001-good"])
        self.assertEqual([c["jobs"] for c in result["columns"] if c["jobs"]], [["001-good"]])
        self.assertEqual(len(result["problems"]), 1, result["problems"])
        self.assertIn(name, result["problems"][0])
        return result["problems"][0]

    def test_job_json_that_is_not_valid_json_is_a_problem(self):
        for text in (b"{", b'{"id": "\xff"}', b"[" * 200000, b'{"cost_usd": NaN}', b'{"cost_usd": -Infinity}',
                     b'{"cost_usd": 1e999}', b'{"pr": ' + b"9" * 400 + b"}"):
            with self.subTest(text=text[:10]):
                shutil.rmtree(self.jobs_dir)
                (self.jobs_dir / "095-broken").mkdir(parents=True)
                (self.jobs_dir / "095-broken" / "job.json").write_bytes(text)
                self.assertTrue(self.bad_folder_problem("095-broken").startswith(
                    "Job 095-broken: job.json is not valid JSON ("))

    def test_a_second_folder_with_an_id_already_used_is_a_problem(self):
        (self.jobs_dir / "002-copy").mkdir()
        (self.jobs_dir / "002-copy" / "job.json").write_text(json.dumps({"id": "001-good", "stage": "build"}))
        self.assertEqual(self.bad_folder_problem("002-copy"),
                         'Job 002-copy: id "001-good" is already used by another job folder')
        self.assertEqual(self.entry("001-good")["title"], "Job 001-good")

    def test_negative_integers_stay_integers_and_the_board_draws(self):
        self.job("001-a", round=-1, pr=-3)
        self.job("002-b")
        result = board(self.jobs_dir)
        self.assertEqual(([j["id"] for j in result["jobs"]], result["problems"]), (["001-a", "002-b"], []))
        a = self.entry("001-a")
        self.assertEqual((a["pr"], type(a["pr"]), a["rounds"]), (-3, int, []))

    def test_a_wrongly_typed_field_is_a_problem(self):
        checked = {"round": 1, "files": {"round-1/checks.md": "GATE: PASS\n"}}
        for fields in ({"round": "2"}, {"round": 2.5}, {"cost_usd": "abc"}, {"cost_usd": [1]}, {"stage": ["build"]},
                       {"brain": "x"}, {"brain": {"commit": 7}}, {"intake": [1]},
                       {"agents": {"reviewers": 3}, **checked}):
            with self.subTest(fields=fields):
                shutil.rmtree(self.jobs_dir)
                self.jobs_dir.mkdir()
                self.job("095-typed", **fields)
                self.assertTrue(self.bad_folder_problem("095-typed").startswith(
                    "Job 095-typed: job.json has a field the board can't use ("))

    def test_a_round_above_the_cap_is_a_problem_and_returns_at_once(self):
        start = time.monotonic()
        self.job("095-huge", round=10 ** 15)
        self.assertEqual(self.bad_folder_problem("095-huge"),
                         "Job 095-huge: job.json has a field the board can't use (ValueError: round "
                         f"{10 ** 15} is above {MAX_ROUNDS})")
        self.assertLess(time.monotonic() - start, 5)

    def test_the_round_cap_is_100(self):
        self.job("095-over", round=101)
        self.assertTrue(self.bad_folder_problem("095-over").endswith("round 101 is above 100)"))
        shutil.rmtree(self.jobs_dir)
        self.jobs_dir.mkdir()
        self.job("001-a", round=100)
        self.assertEqual((len(self.entry("001-a")["rounds"]), board(self.jobs_dir)["problems"]), (100, []))

    def test_a_finite_negative_cost_keeps_its_card_and_its_sign(self):
        self.job("001-a", cost_usd=-1.5)
        result = board(self.jobs_dir)
        self.assertEqual(([j["cost"] for j in result["jobs"]], result["problems"]), ([-1.5], []))

    def test_a_string_cost_that_is_not_finite_is_a_problem_and_board_json_stays_strict(self):
        for cost in ("NaN", "nan", "inf", "-Infinity", "1e999", "9" * 400):
            with self.subTest(cost=cost[:10]):
                shutil.rmtree(self.jobs_dir)
                self.jobs_dir.mkdir()
                self.job("095-cost", cost_usd=cost)
                self.assertTrue(self.bad_folder_problem("095-cost").startswith(
                    "Job 095-cost: job.json has a field the board can't use (ValueError: cost_usd "))
                json.dumps(board(self.jobs_dir), allow_nan=False)

    def test_a_round_at_the_cap_draws_every_round(self):
        self.job("001-a", round=MAX_ROUNDS)
        result = board(self.jobs_dir)
        self.assertEqual(result["problems"], [])
        self.assertEqual([r["n"] for r in self.entry("001-a")["rounds"]], list(range(1, MAX_ROUNDS + 1)))

    def test_repo_skips_an_issue_url_that_is_not_a_string(self):
        self.job("001-a", issue_url=5)
        self.job("002-b", issue_url="https://example.invalid/own/name/issues/2")
        result = board(self.jobs_dir)
        self.assertEqual((result["repo"], result["problems"]), ("own/name", []))

    def test_job_json_with_a_utf8_bom_is_read(self):
        (self.jobs_dir / "001-bom").mkdir()
        (self.jobs_dir / "001-bom" / "job.json").write_bytes(b'\xef\xbb\xbf{"id": "001-bom", "stage": "build"}')
        result = board(self.jobs_dir)
        self.assertEqual(([j["id"] for j in result["jobs"]], result["problems"]), (["001-bom"], []))

    def test_job_json_that_is_a_json_array_is_a_problem(self):
        (self.jobs_dir / "095-list").mkdir()
        (self.jobs_dir / "095-list" / "job.json").write_text('[{"id": "095-list", "stage": "build"}]')
        self.assertEqual(self.bad_folder_problem("095-list"), "Job 095-list: job.json is not a JSON object")

    @unittest.skipIf(os.geteuid() == 0, "root reads a mode-000 folder")
    def test_job_folder_python_cannot_search_is_a_problem(self):
        self.job("095-locked")
        folder = self.jobs_dir / "095-locked"
        folder.chmod(0)
        self.addCleanup(folder.chmod, 0o755)
        self.assertTrue(self.bad_folder_problem("095-locked").startswith("Job 095-locked: job.json can't be read ("))

    def test_repo_from_config_name(self):
        (self.factory / "config.json").write_text(json.dumps({"name": "  my-repo \n"}))
        self.job("001-a", issue_url="https://example.invalid/o/r/issues/1")
        self.assertEqual(board(self.jobs_dir)["repo"], "my-repo")

    def test_repo_from_the_first_issue_url(self):
        (self.factory / "config.json").write_text(json.dumps({"name": " "}))
        self.job("001-a", issue_url="https://example.invalid/issues/1")
        self.job("002-b", issue_url="https://example.invalid/own/name/issues/2")
        self.job("003-c", issue_url="https://example.invalid/other/repo/issues/3")
        self.assertEqual(board(self.jobs_dir)["repo"], "own/name")

    def test_only_the_last_resolver_of_a_small_conflict_runs(self):
        self.job("001-a", stage="approved", resolver_bases=["a", "b"], small_conflict={"round": 1})
        self.assertEqual(self.entry("001-a")["resolvers"],
                         [{"n": 2, "state": "run", "label": "resolver", "title": "resolver working"}])

    def test_repo_with_a_name_that_is_not_a_string(self):
        self.job("001-a", issue_url="https://example.invalid/o/r/issues/1")
        for name in (5, None, ["x"]):
            (self.factory / "config.json").write_text(json.dumps({"name": name}))
            with self.subTest(name=name):
                self.assertEqual(board(self.jobs_dir)["repo"], "o/r")

    def test_repo_with_a_deeply_nested_config(self):
        (self.factory / "config.json").write_text("[" * 200000)
        self.job("001-a", issue_url="https://example.invalid/o/r/issues/1")
        self.assertEqual(board(self.jobs_dir)["repo"], "o/r")

    def test_repo_with_a_config_that_is_not_json(self):
        (self.factory / "config.json").write_text("{not json")
        self.job("001-a", issue_url="https://example.invalid/o/r/issues/1")
        self.assertEqual(board(self.jobs_dir)["repo"], "o/r")
        (self.factory / "config.json").write_text("[1, 2]")
        self.assertEqual(board(self.jobs_dir)["repo"], "o/r")

    def test_board_runs_with_only_a_copy_of_lib_and_no_config(self):
        shutil.copytree(SOURCE / "factory" / "lib", self.factory / "lib")
        self.job("001-a", stage="review")
        script = ("import json, sys; from pathlib import Path; from lib.board import board; "
                  "print(json.dumps(board(Path(sys.argv[1]))))")
        out = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, sys.argv[2]); {script}",
                              str(self.jobs_dir), str(self.factory)],
                             capture_output=True, text=True, cwd=self.factory.parent)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertFalse((self.factory / "config.json").exists())
        self.assertEqual([j["column"] for j in json.loads(out.stdout)["jobs"]], ["Review"])


if __name__ == "__main__":
    unittest.main()
