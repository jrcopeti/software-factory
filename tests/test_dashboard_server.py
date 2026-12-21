"""factory/bin/dashboard's GET /board.json, its GET /pr-state/<n> on the harness's fake gh, and its tour page header."""

import json
import re
import shutil
import subprocess
import sys
import unittest
import urllib.error
import urllib.request

from tests.harness import SOURCE, Env
from tests.dashboard_page import load

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
URL_RE = re.compile(r"^(http://127\.0\.0\.1:\d+)/dashboard\.html$")


class PrStateTest(Env):
    def setUp(self):
        super().setUp()
        self.fixtures["prs"]["7"] = {"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": False}
        self.save_fixtures()

    def serve(self, **config):
        if config:
            self.set_config(**config)
        proc = subprocess.Popen([sys.executable, str(self.repo / "factory" / "bin" / "dashboard"), str(self.repo)],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        m = URL_RE.match(proc.stdout.readline().strip())
        self.assertTrue(m)
        return m.group(1)

    def get(self, base, path):
        try:
            with urllib.request.urlopen(base + path) as r:
                return r.status, r.headers["Content-Type"], json.loads(r.read())
        except urllib.error.HTTPError as err:
            err.close()
            return err.code, None, None

    def test_returns_the_state(self):
        base = self.serve()
        status, ctype, body = self.get(base, "/pr-state/7")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual(body, {"state": "OPEN", "mergeable": "CONFLICTING"})
        self.assertEqual(self.gh_calls(), [["pr", "view", "7", "--json", "state,mergeable"]])

    def test_second_request_within_the_cache_time_makes_no_gh_call(self):
        base = self.serve()
        self.get(base, "/pr-state/7")
        self.get(base, "/pr-state/7")
        self.assertEqual(len(self.gh_calls()), 1)

    def test_non_digit_paths_get_404_and_run_nothing(self):
        base = self.serve()
        for path in ("/pr-state/abc", "/pr-state/12x", "/pr-state/", "/pr-state"):
            self.assertEqual(self.get(base, path)[0], 404, path)
        self.assertEqual(self.gh_calls(), [])

    def test_failing_gh_returns_a_null_state(self):
        base = self.serve()
        status, _, body = self.get(base, "/pr-state/99")
        self.assertEqual((status, body), (200, {"state": None, "mergeable": None}))

    def test_failing_gh_is_called_once_for_two_requests(self):
        base = self.serve()
        self.get(base, "/pr-state/99")
        self.get(base, "/pr-state/99")
        self.assertEqual(len(self.gh_calls()), 1)


class TourPageHeaderTest(Env):
    serve = PrStateTest.serve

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
        base = self.serve()
        for path in ("/jobs/001-x/pr-tour/tour-7.html", "/jobs/001-x/pr-tour/tour-7.html?v=1",
                     "/jobs/001-x/pr-tour/tour%2D7.html", "/jobs/001-x/PR-TOUR/TOUR-7.HTML"):
            self.assertEqual(self.csp(base, path), "sandbox allow-scripts", path)
        for path in ("/dashboard.html", "/jobs/001-x/pr-tour/", "/pr-state/7"):
            self.assertIsNone(self.csp(base, path), path)


class BoardJsonTest(Env):
    serve = PrStateTest.serve
    get = PrStateTest.get

    def test_fixture_jobs_each_get_an_entry(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        status, ctype, body = self.get(self.serve(), "/board.json?t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual([j["id"] for j in body["jobs"]], sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()))
        self.assertEqual(len(body["jobs"]), 11)
        self.assertEqual(body["problems"], [])

    def test_head_gets_the_json_headers_and_no_body(self):
        req = urllib.request.Request(self.serve() + "/board.json", method="HEAD")
        with urllib.request.urlopen(req) as r:
            self.assertEqual((r.status, r.headers["Content-Type"], r.read()), (200, "application/json", b""))
            self.assertGreater(int(r.headers["Content-Length"]), 0)

    def test_a_broken_job_json_is_one_problem_beside_the_good_job(self):
        self.write_job("001-good")
        broken = self.job_dir("099-broken")
        broken.mkdir(parents=True)
        (broken / "job.json").write_text("{")
        status, _, body = self.get(self.serve(), "/board.json")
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
        with urllib.request.urlopen(self.serve() + "/board.json") as r:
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
        status, _, body = self.get(self.serve(), "/board.json")
        self.assertEqual(status, 200)
        self.assertEqual([j["id"] for j in body["jobs"]], ["001-good"])
        self.assertEqual([p.split(":")[0] for p in body["problems"]], ["Job 098-text-round", "Job 099-huge-round"])

    def test_a_string_nan_cost_leaves_the_body_strict_json(self):
        self.write_job("001-good")
        folder = self.job_dir("002-nan")
        folder.mkdir(parents=True)
        (folder / "job.json").write_text('{"id": "002-nan", "title": "t", "stage": "build", "cost_usd": "NaN"}')
        with urllib.request.urlopen(self.serve() + "/board.json") as r:
            body = json.loads(r.read(), parse_constant=lambda c: self.fail(f"board.json holds {c}"))
        self.assertEqual([j["id"] for j in body["jobs"]], ["001-good"])
        self.assertEqual(len(body["problems"]), 1)
        self.assertIn("002-nan", body["problems"][0])

    def test_answers_with_a_config_that_is_not_json(self):
        (self.repo / "factory" / "config.json").write_text("{not json")
        status, _, body = self.get(self.serve(), "/board.json")
        self.assertEqual((status, body["jobs"], body["problems"]), (200, [], []))


class JobJsonTest(Env):
    serve = PrStateTest.serve
    get = PrStateTest.get

    def test_fixture_job_gets_its_card_and_files(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        status, ctype, body = self.get(self.serve(), "/job/008-approved.json?t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual(body["card"]["id"], "008-approved")
        paths = [f["path"] for f in body["files"]]
        self.assertLess(paths.index("decision-1.md"), paths.index("resolver-1.md"))

    def test_an_id_that_is_not_a_job_folder_gets_404(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        (self.repo / "factory" / "jobs" / "x").write_text("{}")
        base = self.serve()
        for path in ("/job/..%2f..%2fconfig.json", "/job/../config.json", "/job/.json", "/job/nope.json",
                     "/job/x.json", "/job/008-approved.json/", "/job/008-approved", "/job/"):
            self.assertEqual(self.get(base, path)[0], 404, path)

    def test_a_percent_encoded_id_is_decoded(self):
        for name in ("001-a b", "002-café"):
            self.write_job(name)
            (self.job_dir(name) / "spec.md").write_text("STATUS: READY\n")
        base = self.serve()
        for name, path in (("001-a b", "/job/001-a%20b.json"), ("002-café", "/job/002-caf%C3%A9.json")):
            status, _, body = self.get(base, path)
            self.assertEqual(status, 200, path)
            self.assertEqual((status, body["card"]["id"], body["files"]),
                             (200, name, [{"path": "spec.md", "group": "Job", "tone": "good"}]), path)

    def test_answers_with_a_config_that_is_not_json(self):
        self.write_job("001-good")
        (self.repo / "factory" / "config.json").write_text("{not json")
        status, _, body = self.get(self.serve(), "/job/001-good.json")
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
