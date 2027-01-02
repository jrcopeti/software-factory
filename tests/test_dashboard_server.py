"""factory/bin/dashboard's GET /, /board.json, /archived-jobs and /job/<id>.json, its POST /archive/<id> and
/unarchive/<id>, its PR status refresh on the harness's fake gh, and its sandbox header on jobs/."""

import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from tests.harness import SOURCE, Env
from tests.dashboard_page import load

sys.path.insert(0, str(SOURCE / "factory"))
from lib.board import board

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
URL_RE = re.compile(r"^(http://127\.0\.0\.1:\d+)/dashboard\.html$")
# A config nested too deep for the json parser.
DEEP_CONFIG = '{"x": ' + "[" * 200000 + "]" * 200000 + "}"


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


def post(base, path, *origins):
    """POST `path` with one Origin header per origin and an empty body: (status, Content-Type, parsed body)."""
    host, port = base.removeprefix("http://").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=30)
    try:
        conn.putrequest("POST", path)
        for origin in origins:
            conn.putheader("Origin", origin)
        conn.putheader("Content-Length", "0")
        conn.endheaders()
        r = conn.getresponse()
        return r.status, r.getheader("Content-Type"), json.loads(r.read())
    finally:
        conn.close()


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
                     "/jobs/001-x/pr-tour/tour%2D7.html", "/jobs/001-x/PR-TOUR/TOUR-7.HTML", "/jobs/001-x/pr-tour/"):
            self.assertEqual(self.csp(base, path), "sandbox allow-scripts", path)
        for path in ("/dashboard.html", "/pr-state/7"):
            self.assertIsNone(self.csp(base, path), path)

    def answer(self, base, method, path):
        """The status and every Content-Security-Policy header of one request, with no redirect followed."""
        conn = http.client.HTTPConnection(base.removeprefix("http://"), timeout=30)
        try:
            conn.request(method, path)
            r = conn.getresponse()
            r.read()
            return r.status, r.headers.get_all("Content-Security-Policy")
        finally:
            conn.close()

    def test_every_path_in_jobs_is_sandboxed_once_and_no_other_path_is(self):
        self.write_job("001-x")
        tour = self.job_dir("001-x") / "pr-tour" / "tour-7.html"
        tour.parent.mkdir()
        sibling = self.repo / "factory" / "jobs-old" / "x.html"
        sibling.parent.mkdir()
        (self.repo / "factory" / "dashboard.html").write_text("<!doctype html>\n")
        for path in (tour, sibling, *(self.job_dir("001-x") / name for name in ("x.html", "x.svg", "x.md"))):
            path.write_text("x\n")
        base = serve(self)
        # None where the status depends on whether the disk ignores letter case.
        inside = {"/jobs/001-x/x.html": 200, "/jobs/001-x/x.svg": 200, "/jobs/001-x/x.md": 200,
                  "/jobs/001-x/pr-tour/tour-7.html": 200, "/jobs/001-x/pr-tour/": 200, "/jobs/": 200, "/jobs": 301,
                  "/jobs/001-x/nope.html": 404, "/jobs-old/../jobs/001-x/x.html": 200, "/%6Aobs/001-x/x.html?t=1": 200,
                  "/JOBS/001-x/x.html": None, "/job%C5%BF/001-x/x.html": None}
        outside = {"/dashboard.html": 200, "/board.json": 200, "/job/001-x.json": 200, "/": 200, "/archived-jobs": 200,
                   "/jobs-old/x.html": 200, "/jobs/../jobs-old/x.html": 200, "/nope": 404}
        for paths, header in ((inside, ["sandbox allow-scripts"]), (outside, None)):
            for path, status in paths.items():
                for method in ("GET", "HEAD"):
                    if (method, path) == ("HEAD", "/job/001-x.json"):
                        continue  # only GET has this route
                    with self.subTest(method=method, path=path):
                        got = self.answer(base, method, path)
                        self.assertEqual(got[1], header)
                        if status is not None:
                            self.assertEqual(got[0], status)

    def test_a_refused_or_unsupported_method_on_a_path_in_jobs_is_sandboxed_too(self):
        base = serve(self)
        for method, status in (("POST", 403), ("DELETE", 501)):
            with self.subTest(method=method):
                self.assertEqual(self.answer(base, method, "/jobs/001-x/x.html"), (status, ["sandbox allow-scripts"]))

    def test_a_bad_request_line_still_gets_an_answer(self):
        host, port = serve(self).removeprefix("http://").split(":")
        with socket.create_connection((host, int(port)), timeout=30) as conn:
            conn.sendall(b"GET / extra HTTP/1.1\r\n\r\n")
            answer = b"".join(iter(lambda: conn.recv(4096), b""))
        self.assertIn(b" 400 ", answer.splitlines()[0])
        self.assertNotIn(b"Content-Security-Policy", answer)


class BoardJsonTest(Env):
    def test_fixture_jobs_each_get_an_entry(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        status, ctype, body = get(serve(self), "/board.json?t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual([j["id"] for j in body["jobs"]], sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()))
        self.assertEqual(len(body["jobs"]), 12)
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


class ArchiveViewTest(Env):
    def test_view_archive_lists_archived_jobs_and_any_other_view_gets_400(self):
        self.write_job("001-old", stage="merged", ended="2026-01-01T00:00:00Z", archived="2026-02-01T00:00:00Z")
        self.write_job("002-new", stage="rejected", ended="2026-01-02T00:00:00Z", archived="2026-02-01T00:00:00Z")
        self.write_job("003-live", stage="build")
        base = serve(self)
        status, ctype, body = get(base, "/board.json?view=archive&t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual([j["id"] for j in body["jobs"]], ["002-new", "001-old"])
        self.assertEqual((body["columns"][-1]["jobs"], body["archived"]), (["002-new", "001-old"], 2))
        status, _, body = get(base, "/board.json?t=1")
        self.assertEqual((status, [j["id"] for j in body["jobs"]], body["archived"]), (200, ["003-live"], 2))
        for query in ("view=nope", "view=", "view=archive&view=archive", "view=ARCHIVE"):
            self.assertEqual(get(base, "/board.json?" + query)[0], 400, query)
        req = urllib.request.Request(base + "/board.json?view=archive", method="HEAD")
        with urllib.request.urlopen(req) as r:
            self.assertEqual((r.status, r.headers["Content-Type"], r.read()), (200, "application/json", b""))

    def test_archived_jobs_serves_the_page(self):
        page = (self.repo / "factory" / "dashboard.html")
        page.write_text("<!doctype html><title>dashboard</title>\n")
        base = serve(self)
        for path in ("/archived-jobs", "/archived-jobs?t=1"):
            with urllib.request.urlopen(base + path) as r:
                self.assertEqual((r.status, r.headers["Content-Type"], r.read()), (200, "text/html", page.read_bytes()))
            req = urllib.request.Request(base + path, method="HEAD")
            with urllib.request.urlopen(req) as r:
                self.assertEqual((r.status, r.headers["Content-Type"], r.read()), (200, "text/html", b""))

    def test_the_root_serves_the_page_with_its_headers_and_other_folders_are_still_listed(self):
        page = self.repo / "factory" / "dashboard.html"
        page.write_text("<!doctype html><title>dashboard</title>\n")
        folder = self.repo / "factory" / "dashboard"
        folder.mkdir(exist_ok=True)
        (folder / "listed.css").write_text("")
        base = serve(self)

        def answer(method, path):
            with urllib.request.urlopen(urllib.request.Request(base + path, method=method)) as r:
                headers = {k: v for k, v in r.headers.items() if k != "Date"}
                return r.status, r.url, headers, r.read()

        for path in ("/", "/?t=1"):
            for method, body in (("GET", page.read_bytes()), ("HEAD", b"")):
                with self.subTest(method=method, path=path):
                    _, _, headers, _ = answer(method, "/dashboard.html")
                    self.assertEqual(answer(method, path), (200, base + path, headers, body))
        self.assertIn(b"listed.css", answer("GET", "/dashboard/")[3])


class ArchiveWriteTest(Env):
    """POST /archive/<id> and /unarchive/<id> on the fixture jobs, through the test repo's real bin/job."""

    def setUp(self):
        super().setUp()
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        self.base = serve(self)

    def files(self):
        """Every file under jobs/ but the empty .lock files `job` leaves, with its bytes, to show nothing changed."""
        jobs = self.repo / "factory" / "jobs"
        return {p.relative_to(jobs).as_posix(): p.read_bytes() for p in sorted(jobs.rglob("*"))
                if p.is_file() and p.name != ".lock"}

    def test_archive_answers_with_the_new_state_and_the_job_leaves_the_board(self):
        status, ctype, body = post(self.base, "/archive/010-merged", self.base)
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual((body["id"], body["kept"]), ("010-merged", False))
        self.assertEqual(body["archived"], self.job_state("010-merged")["archived"])
        _, _, board_view = get(self.base, "/board.json")
        self.assertNotIn("010-merged", [j["id"] for j in board_view["jobs"]])
        self.assertEqual(board_view["archived"], 1)
        _, _, archive_view = get(self.base, "/board.json?view=archive")
        self.assertEqual([j["id"] for j in archive_view["jobs"]], ["010-merged"])

    def test_unarchive_answers_kept_and_a_second_archive_is_skipped_with_200(self):
        self.assertEqual(post(self.base, "/archive/011-rejected", self.base)[0], 200)
        self.assertEqual(post(self.base, "/archive/011-rejected", self.base)[0], 200)
        status, _, body = post(self.base, "/unarchive/011-rejected", self.base)
        self.assertEqual((status, body), (200, {"id": "011-rejected", "archived": None, "kept": True}))

    def test_job_unarchive_runs_while_the_server_still_runs(self):
        self.assertEqual(post(self.base, "/archive/010-merged", self.base)[0], 200)
        res = subprocess.run([sys.executable, str(self.repo / "factory" / "bin" / "job"), "unarchive", "010-merged"],
                             cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        job = self.job_state("010-merged")
        self.assertNotIn("archived", job)
        self.assertIs(job["kept"], True)

    def test_a_post_without_this_servers_own_origin_gets_403_and_changes_nothing(self):
        before = self.files()
        port = self.base.rsplit(":", 1)[1]
        for origins in ((), ("http://example.invalid",), ("null",), (self.base + "/",), (f"http://localhost:{port}",),
                        (self.base.replace("http", "https"),), (self.base, self.base)):
            for path in ("/archive/010-merged", "/unarchive/010-merged", "/nope"):
                status, ctype, body = post(self.base, path, *origins)
                self.assertEqual((status, ctype), (403, "application/json"), (origins, path))
                self.assertIn("error", body)
        self.assertEqual(self.files(), before)

    def test_an_unknown_path_or_an_id_that_is_not_a_job_folder_gets_404_and_runs_nothing(self):
        jobs = self.repo / "factory" / "jobs"
        for name in ("12", "DSB-10", "-x"):
            shutil.copytree(jobs / "010-merged", jobs / name)
        (jobs / "plain").write_text("{}")
        before = self.files()
        for path in ("/archive/nope", "/archive/12", "/archive/DSB-10", "/unarchive/DSB-10", "/archive/-x",
                     "/archive/plain", "/archive/010-merged/", "/archive/", "/archive", "/delete/010-merged",
                     "/archive/..%2f010-merged", "/archive/%2e%2e", "/ARCHIVE/010-merged", "/archive/010-merged?x=1"):
            status, ctype, body = post(self.base, path, self.base)
            self.assertEqual((status, ctype), (404, "application/json"), path)
            self.assertIn("error", body)
        self.assertEqual(self.files(), before)

    def test_a_percent_encoded_id_is_decoded(self):
        self.write_job("012-a b", stage="merged")
        status, _, body = post(self.base, "/archive/012-a%20b", self.base)
        self.assertEqual((status, body["id"]), (200, "012-a b"))

    def test_an_unfinished_job_gets_409_with_jobs_message(self):
        before = self.files()
        status, ctype, body = post(self.base, "/archive/004-build", self.base)
        self.assertEqual((status, ctype), (409, "application/json"))
        self.assertEqual(body["error"],
                         "004-build is in build: only a merged or rejected job can be archived or unarchived")
        self.assertEqual(self.files(), before)

    def test_a_job_that_cant_run_gets_500(self):
        (self.repo / "factory" / "bin" / "job").unlink()
        status, ctype, body = post(self.base, "/archive/010-merged", self.base)
        self.assertEqual((status, ctype), (500, "application/json"))
        self.assertIsInstance(body["error"], str)
        self.assertNotIn("archived", self.job_state("010-merged"))

    def test_a_job_that_crashes_with_exit_1_gets_500_not_409(self):
        (self.repo / "factory" / "bin" / "job").write_text("raise RuntimeError('boom')\n")
        before = self.files()
        status, ctype, body = post(self.base, "/archive/010-merged", self.base)
        self.assertEqual((status, ctype), (500, "application/json"))
        self.assertNotIn("Traceback", body["error"])
        self.assertEqual(self.files(), before)

    def test_a_job_json_that_cant_be_read_after_the_change_gets_500(self):
        (self.repo / "factory" / "bin" / "job").write_text(
            "import pathlib, sys\n"
            "pathlib.Path(sys.argv[0]).parents[1].joinpath('jobs', sys.argv[2], 'job.json').write_text('{')\n")
        status, ctype, body = post(self.base, "/archive/010-merged", self.base)
        self.assertEqual((status, ctype), (500, "application/json"))
        self.assertIsInstance(body["error"], str)

    def test_a_get_or_head_of_a_write_path_changes_no_file(self):
        before = self.files()
        for method in ("GET", "HEAD"):
            for path in ("/archive/010-merged", "/unarchive/010-merged"):
                req = urllib.request.Request(self.base + path, method=method, headers={"Origin": self.base})
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(req)
                caught.exception.close()
                self.assertIn(caught.exception.code, (404, 405), (method, path))
        self.assertEqual(self.files(), before)
        self.assertFalse((self.repo / "factory" / "jobs" / "010-merged" / "events.jsonl").exists())


class JobJsonTest(Env):
    def test_fixture_job_gets_its_card_and_files(self):
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs", dirs_exist_ok=True)
        status, ctype, body = get(serve(self), "/job/008-approved.json?t=1")
        self.assertEqual((status, ctype), (200, "application/json"))
        self.assertEqual(body["card"]["id"], "008-approved")
        paths = [f["path"] for f in body["files"]]
        self.assertLess(paths.index("decision-1.md"), paths.index("round-1/checks.md"))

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



class ReadConfigTest(unittest.TestCase):
    def test_a_config_that_nests_too_deep_to_parse_gives_none_and_the_default_seconds(self):
        mod = load()
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "config.json").write_text(DEEP_CONFIG)
        with mock.patch.object(mod, "FACTORY", tmp):
            self.assertIsNone(mod.read_config())
            self.assertEqual(mod.read_cache_seconds(), 60)

    def read_with(self, content):
        """The cache seconds and the euro rate the server reads from a config.json of these bytes."""
        mod = load()
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "config.json").write_bytes(content)
        with mock.patch.object(mod, "FACTORY", tmp):
            return mod.read_cache_seconds(), mod.read_eur_per_usd()

    def test_a_config_with_a_utf8_bom_is_read(self):
        content = b'\xef\xbb\xbf{"dashboard": {"pr_state_cache_seconds": 120, "eur_per_usd": 0.5}}'
        self.assertEqual(self.read_with(content), (120, 0.5))

    def test_a_config_that_holds_nan_in_another_key_gives_the_defaults(self):
        content = b'{"max_rounds": NaN, "dashboard": {"pr_state_cache_seconds": 120, "eur_per_usd": 0.5}}'
        self.assertEqual(self.read_with(content), (60, None))


class EurPerUsdTest(unittest.TestCase):
    def test_a_finite_number_above_0_is_the_rate_and_anything_else_none(self):
        rate = load().eur_per_usd
        self.assertEqual(rate({"dashboard": {"eur_per_usd": 0.92}}), 0.92)
        self.assertEqual(rate({"dashboard": {"eur_per_usd": 1}}), 1)
        for value in (True, 0, -1, "0.92", float("nan"), float("inf"), 10 ** 400):
            with self.subTest(value=value):
                self.assertIsNone(rate({"dashboard": {"eur_per_usd": value}}))
        for config in ({"dashboard": {}}, {}, {"dashboard": []}, {"dashboard": None}, []):
            with self.subTest(config=config):
                self.assertIsNone(rate(config))


class BoardJsonRateTest(Env):
    def rates(self, base):
        return [get(base, path)[2]["eur_per_usd"] for path in ("/board.json", "/board.json?view=archive")]

    def test_both_views_carry_the_rate_from_the_config_and_follow_an_edit_without_a_restart(self):
        self.write_job("001-a")
        self.set_config(dashboard={"pr_state_cache_seconds": 60, "eur_per_usd": 0.92})
        base = serve(self)
        self.assertEqual(self.rates(base), [0.92, 0.92])
        self.set_config(dashboard={"pr_state_cache_seconds": 60, "eur_per_usd": 1.5})
        self.assertEqual(self.rates(base), [1.5, 1.5])

    def test_both_views_carry_null_with_the_key_missing_or_unusable(self):
        base = serve(self)
        self.assertEqual(self.rates(base), [None, None])
        path = self.repo / "factory" / "config.json"
        for raw in ("true", "0", "-1", '"0.92"', "NaN", "Infinity", "1" + "0" * 400):
            with self.subTest(value=raw):
                config = json.loads(path.read_text())
                config["dashboard"] = {"eur_per_usd": "__RATE__"}
                path.write_text(json.dumps(config).replace('"__RATE__"', raw))
                self.assertEqual(self.rates(base), [None, None])

    def test_both_views_carry_null_and_the_jobs_when_the_config_is_removed_after_the_start(self):
        self.write_job("001-a")
        base = serve(self)
        (self.repo / "factory" / "config.json").unlink()
        for path in ("/board.json", "/board.json?view=archive"):
            status, _, body = get(base, path)
            self.assertEqual((status, body["eur_per_usd"]), (200, None), path)
        self.assertEqual([j["id"] for j in get(base, "/board.json")[2]["jobs"]], ["001-a"])

    def test_both_views_carry_null_with_a_config_that_nests_too_deep_to_parse(self):
        self.write_job("001-a")
        base = serve(self)
        (self.repo / "factory" / "config.json").write_text(DEEP_CONFIG)
        self.assertEqual(self.rates(base), [None, None])

    def test_the_server_starts_and_both_views_carry_null_with_a_config_that_nests_too_deep_from_the_start(self):
        self.write_job("001-a")
        (self.repo / "factory" / "config.json").write_text(DEEP_CONFIG)
        base = serve(self)
        for path in ("/board.json", "/board.json?view=archive"):
            status, _, body = get(base, path)
            self.assertEqual((status, body["eur_per_usd"]), (200, None), path)

    def test_both_views_carry_null_with_a_config_that_is_not_json(self):
        (self.repo / "factory" / "config.json").write_text("{not json")
        self.assertEqual(self.rates(serve(self)), [None, None])


if __name__ == "__main__":
    unittest.main()
