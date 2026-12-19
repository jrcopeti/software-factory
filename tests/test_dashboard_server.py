"""factory/bin/dashboard's GET /pr-state/<n>, on the harness's fake gh, and its tour page header."""

import json
import re
import subprocess
import sys
import unittest
import urllib.error
import urllib.request

from tests.harness import SOURCE, Env
from tests.dashboard_page import load

URL_RE = re.compile(r"^(http://127\.0\.0\.1:\d+)/dashboard\.html$")


class PrStateTest(Env):
    def setUp(self):
        super().setUp()
        self.fixtures["prs"]["7"] = {"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": False}
        self.save_fixtures()

    def serve(self, **config):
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
