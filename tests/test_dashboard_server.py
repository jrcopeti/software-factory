"""factory/bin/dashboard's GET /board.json and GET /job/<id>.json, its PR status refresh on the harness's fake gh,
and its tour page header."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from tests.harness import SOURCE, Env
from tests.dashboard_page import load

sys.path.insert(0, str(SOURCE / "factory"))
from lib.board import board

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
URL_RE = re.compile(r"^(http://127\.0\.0\.1:\d+)/dashboard\.html$")


def serve(test, **config):
    """Start the dashboard on the test's temp repo and return its base URL; stopped at cleanup."""
    if config:
        test.set_config(**config)
    proc = subprocess.Popen([sys.executable, str(test.repo / "factory" / "bin" / "dashboard"), str(test.repo)],
                            env=test.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def stop():
        proc.terminate()
        proc.wait()
        proc.stdout.close()
        proc.stderr.close()

    test.addCleanup(stop)
    m = URL_RE.match(proc.stdout.readline().strip())
    test.assertTrue(m)
    return m.group(1)


def get(base, path):
    try:
        with urllib.request.urlopen(base + path) as r:
            return r.status, r.headers["Content-Type"], json.loads(r.read())
    except urllib.error.HTTPError as err:
        err.close()
        return err.code, None, None


class PrStatusTest(Env):
    """The background refresh on the fake gh: the board carries each open PR's status, and no request waits on gh."""

    VIEW_7 = ["pr", "view", "7", "--json", "state,mergeable,isDraft"]

    def setUp(self):
        super().setUp()
        self.fixtures["prs"]["7"] = {"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": False}
        self.save_fixtures()

    def wait_for(self, done, what):
        deadline = time.time() + 15
        while not done():
            if time.time() > deadline:
                self.fail(f"timed out waiting for {what}")
            time.sleep(0.05)

    def status_of(self, base, job_id):
        return next(j["pr_status"] for j in get(base, "/board.json")[2]["jobs"] if j["id"] == job_id)

    def test_pr_state_path_gets_404(self):
        self.assertEqual(get(serve(self), "/pr-state/7")[0], 404)

    def test_a_conflicting_open_pr_is_a_conflict_on_the_board_and_in_the_job(self):
        self.write_job("001-a", stage="review", pr=7)
        base = serve(self)
        self.wait_for(lambda: self.status_of(base, "001-a") == "Conflict", "the first refresh")
        status, _, body = get(base, "/job/001-a.json")
        self.assertEqual((status, body["card"]["pr_status"]), (200, "Conflict"))
        self.assertEqual(self.gh_calls(), [self.VIEW_7])

    def test_a_failing_gh_gives_no_status_and_is_called_once_in_an_interval(self):
        self.write_job("001-a", stage="review", pr=99)
        base = serve(self)
        self.wait_for(lambda: self.gh_calls(), "the first gh call")
        end = time.time() + 2
        while time.time() < end:
            status, _, body = get(base, "/board.json")
            self.assertEqual((status, body["jobs"][0]["pr_status"]), (200, None))
            time.sleep(0.2)
        self.assertEqual(self.gh_calls(), [["pr", "view", "99", "--json", "state,mergeable,isDraft"]])

    def test_board_json_answers_while_gh_sleeps(self):
        self.fixtures["pr_view_sleep"] = 3
        self.save_fixtures()
        self.write_job("001-a", stage="review", pr=7)
        base = serve(self)
        self.wait_for(lambda: self.gh_calls(), "gh to be called")
        started = time.monotonic()
        status, _, body = get(base, "/board.json")
        self.assertLess(time.monotonic() - started, 1)
        self.assertEqual((status, body["jobs"][0]["pr_status"]), (200, None))

    def test_a_merged_job_with_a_pr_leads_to_no_gh_call(self):
        self.write_job("001-merged", stage="merged", pr=10)
        self.write_job("002-a", stage="review", pr=7)
        base = serve(self)
        self.wait_for(lambda: self.status_of(base, "002-a") == "Conflict", "the first refresh")
        self.assertEqual(self.status_of(base, "001-merged"), None)
        self.assertEqual(self.gh_calls(), [self.VIEW_7])


class PrRefreshTest(Env):
    """PrRefresh itself, started with a short interval, so later passes are seen without the 30-second clamp."""

    def setUp(self):
        super().setUp()
        self.fixtures["prs"]["7"] = {"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": False}
        self.save_fixtures()
        self.write_job("001-a", stage="review", pr=7)
        self.jobs_dir = self.repo / "factory" / "jobs"
        environ = mock.patch.dict(os.environ, self.env)  # the thread's gh is the fake one
        environ.start()
        self.addCleanup(environ.stop)
        self.prs = load().PrRefresh(self.repo, self.jobs_dir, 0.1)
        self.addCleanup(self.prs.stop)  # runs before the environment is restored, so only the fake gh is ever run

    def wait_for_status(self, status):
        deadline = time.time() + 15
        while (shown := board(self.jobs_dir, self.prs.snapshot())["jobs"][0]["pr_status"]) != status:
            if time.time() > deadline:
                self.fail(f"timed out waiting for {status}, the card shows {shown}")
            time.sleep(0.05)

    def test_a_later_pass_shows_the_new_status(self):
        self.prs.start()
        self.wait_for_status("Mergeable")
        self.fixtures["prs"]["7"]["state"] = "MERGED"
        self.save_fixtures()
        self.wait_for_status("Merged")

    def test_a_failed_gh_clears_the_last_good_status(self):
        self.prs.start()
        self.wait_for_status("Mergeable")
        self.fixtures["fail"] = [["pr", "view", "7"]]
        self.save_fixtures()
        self.wait_for_status(None)

    def test_a_pass_that_raises_leaves_the_thread_running(self):
        self.jobs_dir.chmod(0)  # pr_numbers can't list the folder, so each pass raises
        self.addCleanup(self.jobs_dir.chmod, 0o755)
        self.prs.start()
        time.sleep(0.5)
        self.assertEqual(self.gh_calls(), [])
        self.jobs_dir.chmod(0o755)
        self.wait_for_status("Mergeable")

    def start_a_slow_pass(self, seconds):
        """Start the refresh and return once a pass is inside a gh call that sleeps `seconds`."""
        self.prs.start()
        self.wait_for_status("Mergeable")
        self.fixtures["pr_view_sleep"] = seconds
        self.save_fixtures()
        before = len(self.gh_calls())
        deadline = time.time() + 15
        while len(self.gh_calls()) == before:  # a call logged now read the sleep, so a pass is inside gh
            if time.time() > deadline:
                self.fail("timed out waiting for a pass to call gh")
            time.sleep(0.02)

    def test_stop_waits_for_the_pass_in_flight_and_ends_the_thread(self):
        self.start_a_slow_pass(1)
        ended = self.prs.stop(timeout=5)
        self.assertTrue(ended)
        self.assertFalse(self.prs.thread.is_alive())

    def test_stop_with_no_timeout_waits_for_the_pass_in_flight(self):
        self.start_a_slow_pass(1)
        self.assertTrue(self.prs.stop())  # the call the cleanup makes
        self.assertFalse(self.prs.thread.is_alive())

    def test_stop_says_false_while_the_pass_in_flight_outlasts_the_timeout(self):
        self.start_a_slow_pass(2)
        self.assertFalse(self.prs.stop(timeout=0.2))
        self.assertTrue(self.prs.thread.is_alive())
        self.assertTrue(self.prs.stop(timeout=5))  # the pass ends, and with it the thread
        self.assertFalse(self.prs.thread.is_alive())

    def test_stop_on_a_refresh_that_never_started_returns_true(self):
        self.assertTrue(self.prs.stop())


class TourPageHeaderTest(Env):
    def csp(self, base, path):
        """The Content-Security-Policy header of a GET, whatever its status."""
        try:
            with urllib.request.urlopen(base + path) as r:
                return r.headers["Content-Security-Policy"]
        except urllib.error.HTTPError as err:
            err.close()
            return err.headers["Content-Security-Policy"]

    def test_tour_pages_are_sandboxed_and_the_dashboard_is_not(self):
        tour = self.repo / "factory" / "jobs" / "001-x" / "pr-tour" / "tour-7.html"
        tour.parent.mkdir(parents=True)
        tour.write_text("<script>document.title = 'tour'</script>\n")
        base = serve(self)
        for path in ("/jobs/001-x/pr-tour/tour-7.html", "/jobs/001-x/pr-tour/tour-7.html?v=1",
                     "/jobs/001-x/pr-tour/tour%2D7.html", "/jobs/001-x/PR-TOUR/TOUR-7.HTML"):
            self.assertEqual(self.csp(base, path), "sandbox allow-scripts", path)
        for path in ("/dashboard.html", "/jobs/001-x/pr-tour/", "/pr-state/7"):
            self.assertIsNone(self.csp(base, path), path)


class BoardJsonTest(Env):
    def test_fixture_jobs_each_get_an_entry(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        status, ctype, body = get(serve(self), "/board.json?t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual([j["id"] for j in body["jobs"]], sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()))
        self.assertEqual(len(body["jobs"]), 11)
        self.assertEqual(body["problems"], [])

    def test_head_gets_the_json_headers_and_no_body(self):
        req = urllib.request.Request(serve(self) + "/board.json", method="HEAD")
        with urllib.request.urlopen(req) as r:
            self.assertEqual((r.status, r.headers["Content-Type"], r.read()), (200, "application/json", b""))
            self.assertGreater(int(r.headers["Content-Length"]), 0)

    def test_a_broken_job_json_is_one_problem_beside_the_good_job(self):
        self.write_job("001-good")
        broken = self.job_dir("099-broken")
        broken.mkdir(parents=True)
        (broken / "job.json").write_text("{")
        status, _, body = get(serve(self), "/board.json")
        self.assertEqual(status, 200)
        self.assertEqual([j["id"] for j in body["jobs"]], ["001-good"])
        self.assertEqual(len(body["problems"]), 1)
        self.assertIn("099-broken", body["problems"][0])
        self.assertIn("JSON", body["problems"][0])

    def test_a_job_json_with_an_out_of_range_number_leaves_the_body_strict_json(self):
        self.write_job("001-good")
        big = self.job_dir("002-big")
        big.mkdir(parents=True)
        (big / "job.json").write_text('{"id": "002-big", "title": "t", "stage": "build", "cost_usd": 1e999}')
        with urllib.request.urlopen(serve(self) + "/board.json") as r:
            body = json.loads(r.read(), parse_constant=lambda c: self.fail(f"board.json holds {c}"))
        self.assertEqual([j["id"] for j in body["jobs"]], ["001-good"])
        self.assertEqual(len(body["problems"]), 1)
        self.assertIn("002-big", body["problems"][0])

    def test_a_job_json_with_a_wrongly_typed_field_is_one_problem_beside_the_good_job(self):
        self.write_job("001-good")
        for name, fields in (("098-text-round", '"round": "2"'), ("099-huge-round", '"round": 1000000000000000')):
            folder = self.job_dir(name)
            folder.mkdir(parents=True)
            (folder / "job.json").write_text(f'{{"id": "{name}", "title": "t", "stage": "build", {fields}}}')
        status, _, body = get(serve(self), "/board.json")
        self.assertEqual(status, 200)
        self.assertEqual([j["id"] for j in body["jobs"]], ["001-good"])
        self.assertEqual([p.split(":")[0] for p in body["problems"]], ["Job 098-text-round", "Job 099-huge-round"])

    def test_a_string_nan_cost_leaves_the_body_strict_json(self):
        self.write_job("001-good")
        folder = self.job_dir("002-nan")
        folder.mkdir(parents=True)
        (folder / "job.json").write_text('{"id": "002-nan", "title": "t", "stage": "build", "cost_usd": "NaN"}')
        with urllib.request.urlopen(serve(self) + "/board.json") as r:
            body = json.loads(r.read(), parse_constant=lambda c: self.fail(f"board.json holds {c}"))
        self.assertEqual([j["id"] for j in body["jobs"]], ["001-good"])
        self.assertEqual(len(body["problems"]), 1)
        self.assertIn("002-nan", body["problems"][0])

    def test_answers_with_a_config_that_is_not_json(self):
        (self.repo / "factory" / "config.json").write_text("{not json")
        status, _, body = get(serve(self), "/board.json")
        self.assertEqual((status, body["jobs"], body["problems"]), (200, [], []))


class JobJsonTest(Env):
    def test_fixture_job_gets_its_card_and_files(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        status, ctype, body = get(serve(self), "/job/008-approved.json?t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual(body["card"]["id"], "008-approved")
        paths = [f["path"] for f in body["files"]]
        self.assertLess(paths.index("decision-1.md"), paths.index("resolver-1.md"))

    def test_an_id_that_is_not_a_job_folder_gets_404(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        (self.repo / "factory" / "jobs" / "x").write_text("{}")
        base = serve(self)
        for path in ("/job/..%2f..%2fconfig.json", "/job/../config.json", "/job/.json", "/job/nope.json",
                     "/job/x.json", "/job/008-approved.json/", "/job/008-approved", "/job/"):
            self.assertEqual(get(base, path)[0], 404, path)

    def test_a_percent_encoded_id_is_decoded(self):
        for name in ("001-a b", "002-café"):
            self.write_job(name)
            (self.job_dir(name) / "spec.md").write_text("STATUS: READY\n")
        base = serve(self)
        for name, path in (("001-a b", "/job/001-a%20b.json"), ("002-café", "/job/002-caf%C3%A9.json")):
            status, _, body = get(base, path)
            self.assertEqual(status, 200, path)
            self.assertEqual((status, body["card"]["id"], body["files"]),
                             (200, name, [{"path": "spec.md", "group": "Job", "tone": "good"}]), path)

    def test_answers_with_a_config_that_is_not_json(self):
        self.write_job("001-good")
        (self.repo / "factory" / "config.json").write_text("{not json")
        status, _, body = get(serve(self), "/job/001-good.json")
        self.assertEqual((status, body["card"]["id"], body["files"]), (200, "001-good", []))


class CacheSecondsTest(unittest.TestCase):
    def test_clamp(self):
        seconds = load().cache_seconds
        self.assertEqual(seconds({"dashboard": {"pr_state_cache_seconds": 10}}), 30)
        self.assertEqual(seconds({"dashboard": {"pr_state_cache_seconds": 9999}}), 300)
        self.assertEqual(seconds({"dashboard": {"pr_state_cache_seconds": "abc"}}), 60)
        self.assertEqual(seconds({"dashboard": {"pr_state_cache_seconds": True}}), 60)
        self.assertEqual(seconds({"dashboard": {}}), 60)
        self.assertEqual(seconds({}), 60)
        self.assertEqual(seconds({"dashboard": {"pr_state_cache_seconds": 120}}), 120)


if __name__ == "__main__":
    unittest.main()
