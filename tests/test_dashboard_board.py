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
from lib.board import job_files, pr_numbers, pr_status

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
COLUMN_OF = {"intake": "Intake", "needs-info": "Intake", "spec": "Spec", "build": "Build", "prose": "Build",
             "gate": "Build", "review": "Review", "approve": "Approve", "approved": "Owner", "needs-human": "Owner",
             "merged": "Done", "rejected": "Done"}


class FixtureBoardTest(unittest.TestCase):
    def setUp(self):
        self.result = board(FIXTURES)
        self.jobs = {j["id"]: j for j in self.result["jobs"]}

    def test_each_fixture_job_is_in_the_column_of_its_stage(self):
        self.assertEqual(set(self.result), {"repo", "problems", "columns", "jobs", "tokens", "archived"})
        self.assertEqual(self.result["archived"], 0)
        self.assertEqual(len(self.result["jobs"]), 12)
        self.assertEqual(self.result["problems"], [])
        self.assertEqual([c["label"] for c in self.result["columns"]],
                         ["Intake", "Spec", "Build", "Review", "Approve", "Owner", "Done"])
        for job in self.result["jobs"]:
            with self.subTest(job=job["id"]):
                self.assertEqual(job["column"], COLUMN_OF[job["stage"]])
                column = next(c for c in self.result["columns"] if c["label"] == job["column"])
                self.assertIn(job["id"], column["jobs"])
        self.assertEqual(sum(len(c["jobs"]) for c in self.result["columns"]), 12)

    def test_columns_list_jobs_newest_first(self):
        columns = {c["label"]: c for c in self.result["columns"]}
        self.assertEqual(columns["Intake"]["jobs"], ["002-needs-info", "001-intake"])
        self.assertEqual(columns["Build"]["jobs"], ["012-gate", "005-prose", "004-build"])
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

    def test_brain_line_counts_the_applying_rules_and_the_added_notes(self):
        cases = ((["a.md", "b.md", "c.md"], ["n.md"], "4 files used"), (["a.md"], [], "1 file used"),
                 ([], ["n.md"], "1 file used"), ([], [], "0 files used"), (["a.md", "b.md"], None, "2 files used"))
        for f, files in enumerate((None, [], ["a.md"], [f"{n}.md" for n in range(9)])):
            for c, (applies, added, used) in enumerate(cases):
                with self.subTest(files=files, applies=applies, added=added):
                    self.job(f"{f}{c}-a", brain={"commit": "abcdef0123", "files": files, "applies": applies,
                                                 "added": added})
                    self.assertEqual(self.entry(f"{f}{c}-a")["brain"], {"line": f"brain @ abcdef0, {used}"})

    def test_brain_line_with_applies_and_no_added_key(self):
        self.job("001-a", brain={"commit": "abcdef0123", "applies": ["a.md", "b.md"]})
        self.assertEqual(self.entry("001-a")["brain"], {"line": "brain @ abcdef0, 2 files used"})

    def test_brain_line_counts_a_path_in_both_lists_twice(self):
        self.job("001-a", brain={"commit": "abcdef0123", "applies": ["a.md", "b.md"], "added": ["a.md"]})
        self.assertEqual(self.entry("001-a")["brain"], {"line": "brain @ abcdef0, 3 files used"})

    def test_brain_line_without_applies_is_the_commit_alone(self):
        self.job("001-a", brain={"commit": "abcdef0123"})
        self.job("002-b", brain={"commit": "1234567890", "files": ["x.md"], "added": ["n.md"]})
        self.assertEqual(self.entry("001-a")["brain"], {"line": "brain @ abcdef0"})
        self.assertEqual(self.entry("002-b")["brain"], {"line": "brain @ 1234567"})

    def test_a_pin_without_a_commit_has_no_brain_line(self):
        self.job("001-a", brain={"files": ["x.md"], "applies": ["x.md"], "added": []})
        self.assertIsNone(self.entry("001-a")["brain"])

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

    def test_a_malformed_list_in_the_brain_pin_is_a_problem(self):
        bad = (None, "", 0, False, "x.md", {}, {"x.md": 1}, 7, True, ["x.md", 7], [None], [["x.md"]])
        cases = [("applies", value, {"applies": value, "added": []}) for value in bad]
        cases += [("added", value, {"applies": ["x.md"], "added": value}) for value in bad if value is not None]
        for key, value, fields in cases:
            with self.subTest(key=key, value=value):
                shutil.rmtree(self.jobs_dir)
                self.jobs_dir.mkdir()
                self.job("095-brain", brain={"commit": "abcdef0123", "files": [], **fields})
                self.assertEqual(self.bad_folder_problem("095-brain"),
                                 "Job 095-brain: job.json has a field the board can't use (ValueError: brain "
                                 f"{key} is not a list of strings)")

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

    def test_the_board_sums_the_tokens_of_its_cards_and_a_job_without_tokens_adds_nothing(self):
        self.job("001-a", tokens={"input": 1, "output": 20, "cache_write": 300, "cache_read": 4000})
        self.job("002-b", tokens={"input": 50_000, "output": 600_000, "cache_write": 7, "cache_read": 0})
        self.job("003-none")
        self.job("004-max", tokens={"input": 2 ** 53 - 1, "output": 0, "cache_write": 0, "cache_read": 0})
        result = board(self.jobs_dir)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["tokens"], 4321 + 650_007 + 2 ** 53 - 1)
        self.assertEqual(self.entry("001-a")["tokens"],
                         {"input": 1, "output": 20, "cache_write": 300, "cache_read": 4000})
        self.assertIsNone(self.entry("003-none")["tokens"])

    def test_a_bad_tokens_value_is_a_problem_and_board_json_stays_strict(self):
        good = {"input": 1, "output": 2, "cache_write": 3, "cache_read": 4}
        for name, tokens in (("list", [1, 2, 3, 4]), ("string", "1234"), ("null count", {**good, "cache_read": None}),
                             ("missing key", {"input": 1, "output": 2, "cache_write": 3}),
                             ("float", {**good, "input": 5.0}),
                             ("negative", {**good, "output": -1}), ("true", {**good, "cache_write": True}),
                             ("empty object", {}), ("zero", 0), ("empty string", ""), ("false", False),
                             ("above the page's exact range", {**good, "input": 2 ** 53}),
                             ("beyond a float", {**good, "input": int(sys.float_info.max)})):
            with self.subTest(tokens=name):
                shutil.rmtree(self.jobs_dir)
                self.jobs_dir.mkdir()
                self.job("095-tokens", tokens=tokens)
                self.assertTrue(self.bad_folder_problem("095-tokens").startswith(
                    "Job 095-tokens: job.json has a field the board can't use (ValueError: tokens "))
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

    ONE_TOKEN = {"input": 1, "output": 0, "cache_write": 0, "cache_read": 0}

    def done(self, id, ended, archived=True, tokens=1, **fields):
        """A merged job, archived unless told not, with `tokens` input tokens."""
        if archived:
            fields["archived"] = "2026-02-01T00:00:00Z"
        self.job(id, stage="merged", ended=ended, tokens={**self.ONE_TOKEN, "input": tokens}, **fields)

    def ids(self, result, label="Done"):
        return next(c["jobs"] for c in result["columns"] if c["label"] == label)

    def test_the_board_view_leaves_out_archived_jobs_and_counts_them(self):
        self.job("001-live", tokens={**self.ONE_TOKEN, "input": 5})
        self.done("002-kept", "2026-01-02T00:00:00Z", archived=False, tokens=20)
        self.done("003-old", "2026-01-03T00:00:00Z", tokens=300)
        result = board(self.jobs_dir)
        self.assertEqual([j["id"] for j in result["jobs"]], ["001-live", "002-kept"])
        self.assertEqual((self.ids(result), self.ids(result, "Build")), (["002-kept"], ["001-live"]))
        self.assertEqual((result["tokens"], result["archived"]), (25, 1))

    def test_the_archive_view_lists_only_archived_jobs_newest_ended_first(self):
        self.job("001-live", tokens={**self.ONE_TOKEN, "input": 5})
        self.done("002-kept", "2026-01-09T00:00:00Z", archived=False, tokens=20)
        self.done("003-mid", "2026-01-03T00:00:00Z", tokens=300)
        self.done("004-new", "2026-01-05T00:00:00Z", tokens=4000)
        self.done("005-tie", "2026-01-03T00:00:00Z", tokens=50_000)
        self.done("006-none", None, tokens=600_000)
        self.done("007-text", 7, tokens=7_000_000)
        self.done("008-old", "2026-01-01T00:00:00Z", tokens=80_000_000)
        result = board(self.jobs_dir, archive=True)
        order = ["004-new", "003-mid", "005-tie", "008-old", "006-none", "007-text"]
        self.assertEqual([j["id"] for j in result["jobs"]], order)
        self.assertEqual(self.ids(result), order)
        self.assertEqual([c["jobs"] for c in result["columns"][:-1]], [[]] * 6)
        self.assertEqual(result["tokens"], 87_654_300)
        self.assertEqual(result["archived"], 6)
        self.assertEqual(board(self.jobs_dir)["tokens"], 25)

    def test_problems_and_repo_are_the_same_in_both_views(self):
        self.done("001-a", "2026-01-01T00:00:00Z", issue_url="https://example.invalid/o/r/issues/1")
        self.job("002-odd", stage="nope")
        (self.jobs_dir / "003-broken").mkdir()
        (self.jobs_dir / "003-broken" / "job.json").write_text("{")
        views = board(self.jobs_dir), board(self.jobs_dir, archive=True)
        self.assertEqual([v["repo"] for v in views], ["o/r", "o/r"])
        self.assertEqual(views[0]["problems"], views[1]["problems"])
        self.assertEqual(len(views[0]["problems"]), 2, views[0]["problems"])

    def test_an_archived_job_the_board_cant_draw_is_a_problem_and_not_counted(self):
        self.done("001-a", "2026-01-01T00:00:00Z")
        self.job("002-bad", stage="merged", archived="2026-02-01T00:00:00Z", cost_usd="NaN")
        result = board(self.jobs_dir, archive=True)
        self.assertEqual(([j["id"] for j in result["jobs"]], result["archived"]), (["001-a"], 1))
        self.assertEqual(len(result["problems"]), 1)


    def test_a_done_job_with_a_tour_file_for_its_pr_gets_its_path(self):
        self.done("001-merged", "2026-01-01T00:00:00Z", archived=False, pr=7,
                  files={"pr-tour/tour-7.html": "<p>tour</p>"})
        self.assertEqual(self.entry("001-merged")["tour"], "jobs/001-merged/pr-tour/tour-7.html")
        self.assertEqual(job_files(self.jobs_dir, "001-merged")["card"]["tour"], "jobs/001-merged/pr-tour/tour-7.html")

    def test_an_archived_job_with_a_tour_file_gets_its_path_in_the_archive_view(self):
        self.done("001-old", "2026-01-01T00:00:00Z", pr=3, files={"pr-tour/tour-3.html": "<p>tour</p>"})
        result = board(self.jobs_dir, archive=True)
        self.assertEqual([j["tour"] for j in result["jobs"]], ["jobs/001-old/pr-tour/tour-3.html"])

    def test_a_tour_file_for_another_pr_or_a_pr_that_is_not_a_positive_int_gets_none(self):
        self.job("001-other", stage="review", pr=8, files={"pr-tour/tour-7.html": "<p>tour</p>"})
        self.job("002-none", stage="review", pr=None)
        for n, pr, name in ((3, True, "tour-True.html"), (4, "7", "tour-7.html"), (5, 7.0, "tour-7.0.html"),
                            (6, 0, "tour-0.html"), (7, -3, "tour--3.html")):
            self.job(f"00{n}-pr", stage="review", pr=pr,
                     files={f"pr-tour/{name}": "<p>tour</p>", "pr-tour/tour-7.html": "<p>tour</p>",
                            "pr-tour/tour-1.html": "<p>tour</p>"})
        result = board(self.jobs_dir)
        self.assertEqual(result["problems"], [])
        self.assertEqual({j["id"]: j["tour"] for j in result["jobs"]},
                         {"001-other": None, "002-none": None, "003-pr": None, "004-pr": None, "005-pr": None,
                          "006-pr": None, "007-pr": None})


class PrStatusTest(unittest.TestCase):
    """pr_status() and pr_numbers(), and the pr_status board() puts on each card."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.jobs_dir = Path(tmp.name) / "jobs"

    def job(self, id, stage, pr):
        (self.jobs_dir / id).mkdir(parents=True)
        (self.jobs_dir / id / "job.json").write_text(json.dumps({"id": id, "title": id, "stage": stage, "pr": pr}))

    def test_each_gh_answer_gives_its_word(self):
        for answer, word in [
            ({"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": True}, "Draft"),
            ({"state": "OPEN", "mergeable": "UNKNOWN", "isDraft": False}, "Open"),
            ({"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": False}, "Mergeable"),
            ({"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": False}, "Conflict"),
            ({"state": "MERGED", "mergeable": "UNKNOWN", "isDraft": False}, "Merged"),
            ({"state": "CLOSED", "mergeable": "UNKNOWN", "isDraft": False}, "Closed"),
            (None, None),
        ]:
            with self.subTest(answer=answer):
                self.assertEqual(pr_status(answer), word)

    def test_an_open_draft_that_conflicts_is_a_draft(self):
        self.assertEqual(pr_status({"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": True}), "Draft")

    def test_an_answer_with_no_known_state_gives_none(self):
        for answer in ([], "OPEN", {}, {"state": "DRAFT", "mergeable": "MERGEABLE", "isDraft": False}):
            with self.subTest(answer=answer):
                self.assertIsNone(pr_status(answer))

    def test_pr_numbers_skips_done_jobs_and_a_pr_that_is_not_a_positive_int(self):
        self.job("001-open", "review", 1)
        self.job("002-approved", "approved", 2)
        self.job("003-merged", "merged", 3)
        self.job("004-rejected", "rejected", 4)
        self.job("005-string", "review", "5")
        self.job("006-bool", "review", True)
        self.job("007-zero", "review", 0)
        self.job("008-negative", "review", -8)
        self.job("009-float", "review", 9.0)
        self.job("010-none", "build", None)
        (self.jobs_dir / "011-list").mkdir()
        (self.jobs_dir / "011-list" / "job.json").write_text("[11]")
        self.assertEqual(sorted(pr_numbers(self.jobs_dir)), [1, 2])
        self.assertEqual(pr_numbers(self.jobs_dir / "missing"), [])

    def test_board_puts_the_status_on_an_open_job_and_none_on_a_merged_one(self):
        self.job("001-open", "approved", 1)
        self.job("002-merged", "merged", 2)
        conflict = {"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": False}
        answers = {1: conflict, 2: conflict}
        cards = {j["id"]: j for j in board(self.jobs_dir, answers)["jobs"]}
        self.assertEqual((cards["001-open"]["pr_status"], cards["002-merged"]["pr_status"]), ("Conflict", None))
        self.assertEqual(job_files(self.jobs_dir, "001-open", answers)["card"]["pr_status"], "Conflict")
        self.assertEqual(job_files(self.jobs_dir, "002-merged", answers)["card"]["pr_status"], None)

    def test_an_open_pr_with_an_odd_mergeable_is_open_and_keeps_its_card(self):
        self.job("001-open", "review", 1)
        for mergeable in ([], {}, None):
            with self.subTest(mergeable=mergeable):
                answer = {"state": "OPEN", "mergeable": mergeable, "isDraft": False}
                self.assertEqual(pr_status(answer), "Open")
                result = board(self.jobs_dir, {1: answer})
                self.assertEqual(([j["pr_status"] for j in result["jobs"]], result["problems"]), (["Open"], []))

    def test_a_job_whose_stage_is_a_list_or_object_leaves_the_other_prs_listed(self):
        self.job("001-open", "review", 1)
        self.job("002-list", ["review"], 2)
        self.job("003-object", {"x": 1}, 3)
        self.assertEqual(pr_numbers(self.jobs_dir), [1, 2, 3])

    def test_without_answers_every_card_has_no_status(self):
        self.job("001-open", "approved", 1)
        self.assertIsNone(board(self.jobs_dir)["jobs"][0]["pr_status"])
        self.assertIsNone(job_files(self.jobs_dir, "001-open")["card"]["pr_status"])
        self.assertIsNone(board(self.jobs_dir, {})["jobs"][0]["pr_status"])


class JobFilesTest(unittest.TestCase):
    """job_files(): the drawer's card and file list for one job folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.jobs_dir = Path(tmp.name) / "jobs"
        self.folder = self.jobs_dir / "001-a"
        self.folder.mkdir(parents=True)
        (self.folder / "job.json").write_text(json.dumps({"id": "001-a", "title": "t", "stage": "build"}))

    def write(self, files):
        for name, text in files.items():
            (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / name).write_text(text)

    def paths(self):
        return [f["path"] for f in job_files(self.jobs_dir, "001-a")["files"]]

    def test_fixture_job_lists_its_files_in_order_with_groups(self):
        result = job_files(FIXTURES, "008-approved")
        self.assertEqual(result["card"], next(j for j in board(FIXTURES)["jobs"] if j["id"] == "008-approved"))
        self.assertEqual([(f["path"], f["group"]) for f in result["files"]],
                         [("decision-1.md", "Job"), ("resolver-1.md", "Job"), ("resolver-2.md", "Job"),
                          ("round-1/checks.md", "Round 1"), ("round-1/review-code.md", "Round 1"),
                          ("round-1/review-spec.md", "Round 1")])

    def test_order_of_stage_decision_extra_and_round_files(self):
        order = ["issue.md", "intake.md", "spec.md", "build.md", "prose.md", "decision-1.md", "decision-2.md",
                 "decision.md", "rejection.md", "feedback-1.md", "intake-1.md", "resolver-1.md",
                 "round-2/checks.md", "round-2/review-code.md", "round-2/review-spec.md",
                 "round-2/review-adversarial.md", "round-2/review-mutant.md", "round-2/review-security.md",
                 "round-2/review-ux.md", "round-2/review-ui.md", "round-10/checks.md"]
        self.write({name: "x\n" for name in reversed(order)})
        self.assertEqual(self.paths(), order)

    def test_every_file_of_a_round_comes_before_the_next_round(self):
        self.write({"round-2/checks.md": "", "round-1/review-ui.md": "", "round-1/checks.md": "",
                    "round-2/review-ui.md": ""})
        files = job_files(self.jobs_dir, "001-a")["files"]
        self.assertEqual([(f["path"], f["group"]) for f in files],
                         [("round-1/checks.md", "Round 1"), ("round-1/review-ui.md", "Round 1"),
                          ("round-2/checks.md", "Round 2"), ("round-2/review-ui.md", "Round 2")])

    def test_an_unknown_round_file_comes_first_in_its_round(self):
        self.write({"round-1/checks.md": "", "round-1/notes.md": "", "round-1/sub/deep.md": ""})
        self.assertEqual(self.paths(), ["round-1/notes.md", "round-1/sub/deep.md", "round-1/checks.md"])

    def test_nested_file_is_listed_with_its_group_and_other_files_are_not(self):
        self.write({"notes/a/b.md": "x", "round-3/x/y.md": "x", "spec.md": "x", "notes.txt": "x", "job.md/c.md": "x"})
        files = job_files(self.jobs_dir, "001-a")["files"]
        self.assertEqual([(f["path"], f["group"]) for f in files],
                         [("spec.md", "Job"), ("job.md/c.md", "job.md"), ("notes/a/b.md", "notes"),
                          ("round-3/x/y.md", "Round 3")])

    def test_symlinked_folders_are_not_followed(self):
        other = self.jobs_dir.parent / "other"
        other.mkdir()
        (other / "x.md").write_text("x")
        os.symlink(other, self.folder / "link")
        os.symlink(self.folder, self.folder / "loop")
        self.write({"spec.md": "x"})
        self.assertEqual(self.paths(), ["spec.md"])

    def test_tone_of_each_first_line(self):
        lines = {
            "good": ["VERDICT: PASS", "VERDICT:PASS", "VERDICT:   PASS", "GATE: PASS", "GATE:PASS", "APPROVE",
                     "STATUS: READY", "STATUS:READY", "DECISION: ACCEPT", "DECISION:ACCEPT", "RESOLVED 1a2b3c4",
                     "  APPROVE  ", "RECHECK: 0 follow-up, 8 skip, 0 not judged",
                     "RECHECK:0 follow-up, 0 skip, 3 not judged", "RECHECK: 0 follow-up, 8 skip, 4 done, 0 not judged",
                     "RECHECK: 00 follow-up, 1 skip, 0 not judged",
                     "RECHECK: " + "0" * 5000 + " follow-up, 0 skip, 0 not judged"],
            "warn": ["VERDICT: CHANGES", "VERDICT:CHANGES", "DECISION: NEEDS-INFO", "DECISION:NEEDS-INFO",
                     "RECHECK: 1 follow-up, 8 skip, 0 not judged", "RECHECK: 10 follow-up, 0 skip, 2 not judged",
                     "RECHECK: 9 follow-up, 20 skip, 24 done, 24 not judged",
                     "RECHECK: " + "1" * 5000 + " follow-up, 0 skip, 0 not judged"],
            "stop": ["BLOCKED: no way", "BLOCKED:", "ESCALATE", "REJECTED", "STATUS: BLOCKED", "STATUS:BLOCKED",
                     "GATE: FAIL", "GATE:FAIL", "DECISION: REJECT", "DECISION:REJECT"],
            None: ["APPROVED", "VERDICT: PASSED", "RESOLVED", "RESOLVED a b", "XBLOCKED: no", "ESCALATE now",
                   "verdict: pass", "# Build", "", "RECHECK: 0 follow-up",
                   "RECHECK: no follow-up, 1 skip, 0 not judged",
                   "RECHECK: 0 follow-up, 8 skip, 0 not judged, more", "RECHECK: -1 follow-up, 8 skip, 0 not judged"],
        }
        for want, texts in lines.items():
            for text in texts:
                with self.subTest(line=text):
                    (self.folder / "f.md").write_text(text + "\nVERDICT: PASS\n")
                    self.assertEqual(job_files(self.jobs_dir, "001-a")["files"][0]["tone"], want)

    def test_none_for_an_id_that_is_not_a_folder_name(self):
        (self.jobs_dir / "plain.md").write_text("x")
        for job_id in ("nope", "..", "../jobs", ".", "", "001-a/", "plain.md", "001-a/../001-a"):
            with self.subTest(job_id=job_id):
                self.assertIsNone(job_files(self.jobs_dir, job_id))
        self.assertIsNone(job_files(self.jobs_dir / "missing", "001-a"))

    def test_card_is_none_for_a_broken_or_missing_job_json(self):
        self.write({"spec.md": "STATUS: READY"})
        for text in ("{", "[1]", '{"id": "001-a", "round": "2"}', '{"id": "001-a", "cost_usd": "NaN"}'):
            with self.subTest(text=text):
                (self.folder / "job.json").write_text(text)
                self.assertEqual(job_files(self.jobs_dir, "001-a"),
                                 {"card": None, "files": [{"path": "spec.md", "group": "Job", "tone": "good"}]})
        (self.folder / "job.json").unlink()
        self.assertIsNone(job_files(self.jobs_dir, "001-a")["card"])


if __name__ == "__main__":
    unittest.main()
