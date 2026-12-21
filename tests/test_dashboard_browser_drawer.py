"""Open the real dashboard over the fixture jobs and check what the drawer draws from GET /job/<id>.json:
the file dots, the start and end times, a late fetch from an earlier job, and the verdict banner."""

import json
import shutil
import subprocess
import sys
import time

from tests.git_env import clean_env
from tests.harness import SOURCE, Env

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
MISSING = ("agent-browser is not on PATH. Install it with `npm install -g agent-browser`, "
           "then run `agent-browser install`.")
CARDS = "JSON.stringify([...document.querySelectorAll('[data-job]')].map(c => c.dataset.job))"
DRAWER = ("JSON.stringify({num: document.getElementById('d-num').textContent,"
          " times: document.getElementById('d-times').textContent,"
          " files: [...document.querySelectorAll('#d-files button.file')].map(b => b.dataset.file),"
          " on: [...document.querySelectorAll('#d-files button.file.on')].map(b => b.dataset.file),"
          " dots: Object.fromEntries([...document.querySelectorAll('#d-files button.file')]"
          ".map(b => [b.dataset.file, b.querySelector('.v').className])),"
          " doc: document.getElementById('d-doc').textContent,"
          " verdict: [...document.querySelectorAll('#d-doc .verdict')].map(v => [v.className, v.textContent]),"
          " status: document.getElementById('status').className,"
          " statusText: document.getElementById('status').textContent})")
# Every fetch whose URL names the job is held until window.releaseHeld() runs; later ones then pass straight through.
HOLD = ("(() => { const real = window.fetch; window.held = []; window.settled = 0; window.released = false;"
        " window.fetch = (url, opts) => {"
        " if (window.released || !String(url).includes('%s')) return real(url, opts);"
        " return new Promise((resolve) => window.held.push(resolve))"
        ".then(() => real(url, opts)).finally(() => { window.settled++ }) };"
        " window.releaseHeld = () => { window.released = true; window.held.splice(0).forEach((go) => go()); return 'released' };"
        " return JSON.stringify('held') })()")
# The same, but each held fetch fails, as when the server stops, once it is let through.
FAIL = HOLD.replace(".then(() => real(url, opts))", ".then(() => { throw new TypeError('Failed to fetch') })")
HELD = "JSON.stringify({held: window.held.length, settled: window.settled})"
# Every fetch whose URL names the job fails at once, every time.
REJECT = ("(() => { const real = window.fetch;"
          " window.fetch = (url, opts) => String(url).includes('%s')"
          " ? Promise.reject(new TypeError('Failed to fetch')) : real(url, opts);"
          " return JSON.stringify('rejecting') })()")
# Notes whether the status bar ever showed an error, however briefly.
WATCH = ("(() => { const bar = document.getElementById('status'); window.sawError = '';"
         " new MutationObserver(() => { if (bar.classList.contains('error')) window.sawError = bar.textContent })"
         ".observe(bar, {attributes: true, childList: true, subtree: true, characterData: true});"
         " return JSON.stringify('watching') })()")
SETTLED = "JSON.stringify(document.querySelector('.drawer').getAnimations().length > 0)"


class DashboardDrawerBrowserTest(Env):
    def setUp(self):
        super().setUp()
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.session = self.tmp.name
        self.addCleanup(lambda: subprocess.run(["agent-browser", "--session", self.session, "close"],
                                               capture_output=True, text=True, timeout=60))
        shutil.copy2(SOURCE / "factory" / "dashboard.html", self.repo / "factory" / "dashboard.html")
        shutil.copytree(SOURCE / "factory" / "dashboard", self.repo / "factory" / "dashboard")
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs")

    def browse(self, *args):
        res = subprocess.run(["agent-browser", "--session", self.session, *args],
                             env=clean_env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, f"agent-browser {' '.join(args)} failed: {res.stdout}{res.stderr}")
        return res.stdout

    def page(self, js):
        return json.loads(json.loads(self.browse("eval", js)))

    def click(self, selector):
        """Click once the element can be reached: a closing drawer covers the cards for a moment."""
        deadline = time.time() + 20
        while True:
            res = subprocess.run(["agent-browser", "--session", self.session, "click", selector],
                                 env=clean_env(), capture_output=True, text=True, timeout=60)
            if res.returncode == 0:
                return
            out = res.stdout + res.stderr
            if not ("not visible" in out or "cover" in out) or time.time() > deadline:
                self.fail(f"agent-browser click {selector} failed: {res.stdout}{res.stderr}")
            time.sleep(0.2)

    def wait_for(self, js, done, what):
        deadline = time.time() + 20
        while True:
            value = self.page(js)
            if done(value):
                return value
            if time.time() > deadline:
                self.fail(f"timed out waiting for {what}: {value}")
            time.sleep(0.2)

    def open_board(self):
        proc = subprocess.Popen([sys.executable, str(self.repo / "factory" / "bin" / "dashboard"), str(self.repo)],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        self.browse("open", proc.stdout.readline().strip())
        self.wait_for(CARDS, lambda cards: "010-merged" in cards, "the fixture cards")

    def open_drawer(self, job_id, done=lambda d: True):
        self.click(f'[data-job="{job_id}"]')
        shown = self.wait_for(DRAWER, lambda d: d["num"].startswith(job_id) and d["files"] and done(d),
                              f"the drawer of {job_id}")
        self.wait_for(SETTLED, lambda moving: not moving, "the drawer to stop sliding")  # a click mid-slide misses
        return shown

    def local_time(self, value):
        return self.page(f"JSON.stringify(new Date({json.dumps(value)}).toLocaleString())")

    def test_a_closed_files_dot_follows_its_first_line(self):
        self.write_job("097-dot", stage="review", round=1)
        review = self.job_dir("097-dot") / "round-1" / "review-code.md"
        review.parent.mkdir()
        review.write_text("VERDICT: CHANGES\n")
        (self.job_dir("097-dot") / "spec.md").write_text("# Spec\n")
        self.open_board()
        shown = self.open_drawer("097-dot", lambda d: "round-1/review-code.md" in d["dots"])
        self.assertEqual(shown["on"], ["spec.md"])
        self.assertEqual(shown["dots"]["round-1/review-code.md"], "v warn")
        review.write_text("VERDICT: PASS\n")
        shown = self.wait_for(DRAWER, lambda d: d["dots"].get("round-1/review-code.md") == "v good",
                              "the review's dot to turn good")
        self.assertNotIn("error", shown["status"].split(), shown["statusText"])
        self.assertEqual(shown["on"], ["spec.md"])

    def test_the_header_shows_the_start_and_once_ended_the_end_time(self):
        merged = json.loads((FIXTURES / "010-merged" / "job.json").read_text())
        live = json.loads((FIXTURES / "001-intake" / "job.json").read_text())
        self.open_board()
        started, ended = self.local_time(merged["started"]), self.local_time(merged["ended"])
        shown = self.open_drawer("010-merged", lambda d: d["times"].startswith("Started"))
        self.assertEqual(shown["times"], f"Started {started} · Ended {ended}")
        self.browse("press", "Escape")
        shown = self.open_drawer("001-intake", lambda d: d["times"] != f"Started {started} · Ended {ended}")
        self.assertEqual(shown["times"], f"Started {self.local_time(live['started'])}")
        self.assertNotIn("Ended", shown["times"])

    def test_a_late_fetch_from_an_earlier_job_leaves_the_drawer_alone(self):
        self.late_fetch("098-slow")

    def test_a_late_file_text_from_an_earlier_job_leaves_the_drawer_alone(self):
        self.late_fetch("jobs/098-slow/")  # job/098-slow.json answers, the open file's text is held

    def late_fetch(self, held_url):
        """Hold the fetches of job 098-slow whose URL holds held_url, open 099-fast and click a file, then release."""
        for job_id in ("098-slow", "099-fast"):
            self.write_job(job_id, stage="build")
            (self.job_dir(job_id) / "spec.md").write_text(f"STATUS: READY\n\nThe spec of {job_id}.\n")
            (self.job_dir(job_id) / "build.md").write_text(f"# Build\n\nThe build of {job_id}.\n")
        (self.job_dir("098-slow") / "issue.md").write_text("# Issue\n\nThe issue of 098-slow.\n")
        self.open_board()
        self.wait_for(CARDS, lambda cards: "099-fast" in cards, "the cards of the two jobs")
        self.page(HOLD % held_url)
        self.click('[data-job="098-slow"]')
        self.wait_for(HELD, lambda h: h["held"] > 0, f"a held fetch of {held_url}")
        # Open the second job while the first one's drawer is still waiting, the way a card click does.
        self.page("JSON.stringify(document.querySelector('[data-job=\"099-fast\"]').click() ?? 'clicked')")
        self.wait_for(DRAWER, lambda d: d["num"].startswith("099-fast") and d["files"], "the drawer of 099-fast")
        self.wait_for(SETTLED, lambda moving: not moving, "the drawer to stop sliding")
        self.click('[data-file="build.md"]')
        self.wait_for(DRAWER, lambda d: "The build of 099-fast." in d["doc"], "the build file of 099-fast")
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held fetches to settle")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to draw if they would
        shown = self.page(DRAWER)
        self.assertEqual(shown["files"], ["spec.md", "build.md"])
        self.assertEqual(shown["on"], ["build.md"])
        self.assertIn("The build of 099-fast.", shown["doc"])
        self.assertNotIn("098-slow", shown["doc"])
        self.assertTrue(shown["num"].startswith("099-fast"), shown["num"])

    def test_the_banner_takes_its_tone_from_the_server(self):
        self.open_board()
        self.open_drawer("008-approved")
        self.click('[data-file="resolver-2.md"]')
        shown = self.wait_for(DRAWER, lambda d: d["on"] == ["resolver-2.md"] and d["verdict"], "the resolver-2 banner")
        self.assertEqual(shown["verdict"], [["verdict stop", "RESOLVE: BLOCKED"]])
        self.click('[data-file="decision-1.md"]')
        shown = self.wait_for(DRAWER, lambda d: d["on"] == ["decision-1.md"] and d["verdict"]
                              and "good" in d["verdict"][0][0], "the decision-1 banner")
        self.assertEqual(shown["verdict"], [["verdict good", "APPROVE"]])

    def test_the_banner_follows_a_first_line_rewritten_between_the_two_fetches(self):
        self.write_job("096-flip", stage="review", round=1)
        review = self.job_dir("096-flip") / "round-1" / "review-code.md"
        review.parent.mkdir()
        review.write_text("VERDICT: PASS\n\nAll good.\n")
        self.open_board()
        self.open_drawer("096-flip", lambda d: d["verdict"] == [["verdict good", "VERDICT: PASS"]])
        # The endpoint reads the old first line, the held text fetch then reads the new one.
        self.page(HOLD % "review-code.md")
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held text fetch")
        review.write_text("VERDICT: CHANGES\n\nFix it.\n")
        self.page("JSON.stringify(window.releaseHeld())")
        shown = self.wait_for(DRAWER, lambda d: d["verdict"] == [["verdict warn", "VERDICT: CHANGES"]],
                              "the banner to turn warn")
        self.assertEqual(shown["dots"]["round-1/review-code.md"], "v warn")

    def test_a_removed_job_folder_leaves_the_drawer_and_the_status_bar_alone(self):
        self.write_job("095-gone", stage="build")
        (self.job_dir("095-gone") / "spec.md").write_text("STATUS: READY\n\nThe spec of 095-gone.\n")
        self.open_board()
        self.open_drawer("095-gone", lambda d: "The spec of 095-gone." in d["doc"])
        shutil.rmtree(self.job_dir("095-gone"))
        self.wait_for(CARDS, lambda cards: "095-gone" not in cards, "the card of 095-gone to leave the board")
        time.sleep(4.5)  # two more polls
        shown = self.page(DRAWER)
        self.assertNotIn("error", shown["status"].split(), shown["statusText"])
        self.assertEqual(shown["files"], ["spec.md"])
        self.assertIn("The spec of 095-gone.", shown["doc"])

    def test_a_job_with_no_card_keeps_its_header_and_still_draws_its_files(self):
        self.write_job("094-broken", stage="review", round=1)
        review = self.job_dir("094-broken") / "round-1" / "review-code.md"
        review.parent.mkdir()
        review.write_text("VERDICT: CHANGES\n")
        (self.job_dir("094-broken") / "spec.md").write_text("# Spec\n")
        self.open_board()
        before = self.open_drawer("094-broken", lambda d: "round-1/review-code.md" in d["dots"])
        (self.job_dir("094-broken") / "job.json").write_text("{")
        review.write_text("VERDICT: PASS\n")
        shown = self.wait_for(DRAWER, lambda d: d["dots"].get("round-1/review-code.md") == "v good",
                              "the review's dot to turn good with no card")
        self.assertEqual((shown["num"], shown["times"]), (before["num"], before["times"]))
        self.assertEqual(self.page("JSON.stringify(document.getElementById('d-title').textContent)"),
                         "Add dark mode to the app")
        self.assertEqual(shown["on"], ["spec.md"])
        self.wait_for(DRAWER, lambda d: "094-broken: job.json is not valid JSON" in d["statusText"],
                      "the board's problem line in the status bar")

    def test_the_document_redraws_only_when_the_open_file_changes(self):
        self.write_job("093-same", stage="build")
        (self.job_dir("093-same") / "issue.md").write_text("STATUS: READY\n\nThe issue text.\n")
        spec = self.job_dir("093-same") / "spec.md"
        spec.write_text("STATUS: READY\n\nThe spec text.\n")
        self.open_board()
        self.open_drawer("093-same", lambda d: "The issue text." in d["doc"])
        self.page("JSON.stringify((window.kept = document.getElementById('d-doc').firstElementChild).tagName)")
        time.sleep(4.5)  # two more polls with no file change
        self.assertTrue(self.page("JSON.stringify(window.kept.isConnected)"), "an unchanged file was redrawn")
        # Both files have the same tone, so only their text tells them apart.
        self.click('[data-file="spec.md"]')
        shown = self.wait_for(DRAWER, lambda d: "The spec text." in d["doc"], "the spec's text")
        self.assertNotIn("The issue text.", shown["doc"])
        spec.write_text("STATUS: READY\n\nThe spec text.\n\nA line added later.\n")
        self.wait_for(DRAWER, lambda d: "A line added later." in d["doc"], "the spec's new line")

    def test_opening_a_card_with_no_job_folder_shows_that_card_and_the_error(self):
        self.write_job("093-first", stage="build")
        (self.job_dir("093-first") / "spec.md").write_text("STATUS: READY\n\nThe spec of 093-first.\n")
        # board() takes the card id from job.json, and the endpoint matches folder names.
        self.write_job("092-other", stage="build", title="The other job")
        (self.job_dir("092-other") / "spec.md").write_text("STATUS: READY\n\nThe spec of 092-other.\n")
        self.job_dir("092-other").rename(self.job_dir("092-folder"))
        self.open_board()
        self.wait_for(CARDS, lambda cards: "092-other" in cards, "the card whose id is not its folder")
        self.open_drawer("093-first", lambda d: "The spec of 093-first." in d["doc"])
        self.browse("press", "Escape")
        self.click('[data-job="092-other"]')
        shown = self.wait_for(DRAWER, lambda d: "HTTP 404" in d["doc"], "the 404 note")
        self.assertTrue(shown["num"].startswith("092-other"), shown["num"])
        self.assertEqual(self.page("JSON.stringify(document.getElementById('d-title').textContent)"),
                         "The other job")
        self.assertEqual(shown["files"], [])
        self.assertNotIn("093-first", shown["doc"])

    def test_a_late_404_from_an_earlier_job_leaves_the_drawer_and_the_status_bar_alone(self):
        self.write_job("099-fast", stage="build")
        (self.job_dir("099-fast") / "spec.md").write_text("STATUS: READY\n\nThe spec of 099-fast.\n")
        # board() takes the card id from job.json, and the endpoint matches folder names, so 092-other answers 404.
        self.write_job("092-other", stage="build")
        self.job_dir("092-other").rename(self.job_dir("092-folder"))
        self.open_board()
        self.wait_for(CARDS, lambda cards: "092-other" in cards and "099-fast" in cards, "the cards of the two jobs")
        self.page(HOLD % "092-other")
        self.click('[data-job="092-other"]')
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held fetch of job/092-other.json")
        self.page("JSON.stringify(document.querySelector('[data-job=\"099-fast\"]').click() ?? 'clicked')")
        self.wait_for(DRAWER, lambda d: "The spec of 099-fast." in d["doc"], "the drawer of 099-fast")
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held 404s to settle")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to draw if they would
        shown = self.page(DRAWER)
        self.assertTrue(shown["num"].startswith("099-fast"), shown["num"])
        self.assertIn("The spec of 099-fast.", shown["doc"])
        self.assertNotIn("HTTP 404", shown["doc"])
        self.assertNotIn("error", shown["status"].split(), shown["statusText"])

    def test_a_late_404_on_an_earlier_jobs_file_text_leaves_the_drawer_alone(self):
        for job_id in ("098-slow", "099-fast"):
            self.write_job(job_id, stage="build")
            (self.job_dir(job_id) / "spec.md").write_text(f"STATUS: READY\n\nThe spec of {job_id}.\n")
        self.open_board()
        self.wait_for(CARDS, lambda cards: "099-fast" in cards, "the cards of the two jobs")
        self.page(HOLD % "jobs/098-slow/")
        self.click('[data-job="098-slow"]')
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held text fetch of 098-slow")
        # The held file goes away before its fetch is let through, so the late answer is a 404.
        (self.job_dir("098-slow") / "spec.md").unlink()
        self.page("JSON.stringify(document.querySelector('[data-job=\"099-fast\"]').click() ?? 'clicked')")
        self.wait_for(DRAWER, lambda d: "The spec of 099-fast." in d["doc"], "the drawer of 099-fast")
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held fetches to settle")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to draw if they would
        shown = self.page(DRAWER)
        self.assertTrue(shown["num"].startswith("099-fast"), shown["num"])
        self.assertIn("The spec of 099-fast.", shown["doc"])
        self.assertNotIn("HTTP 404", shown["doc"])
        self.assertNotIn("error", shown["status"].split(), shown["statusText"])

    def test_a_failed_fetch_from_an_earlier_job_leaves_the_drawer_and_the_status_bar_alone(self):
        for job_id in ("098-slow", "099-fast"):
            self.write_job(job_id, stage="build")
            (self.job_dir(job_id) / "spec.md").write_text(f"STATUS: READY\n\nThe spec of {job_id}.\n")
        self.open_board()
        self.wait_for(CARDS, lambda cards: "099-fast" in cards, "the cards of the two jobs")
        self.page(FAIL % "job/098-slow.json")
        self.click('[data-job="098-slow"]')
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held fetch of job/098-slow.json")
        self.page("JSON.stringify(document.querySelector('[data-job=\"099-fast\"]').click() ?? 'clicked')")
        self.wait_for(DRAWER, lambda d: "The spec of 099-fast." in d["doc"], "the drawer of 099-fast")
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held fetches to fail")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to draw if they would
        shown = self.page(DRAWER)
        self.assertTrue(shown["num"].startswith("099-fast"), shown["num"])
        self.assertIn("The spec of 099-fast.", shown["doc"])
        self.assertNotIn("Failed to fetch", shown["doc"])
        self.assertNotIn("error", shown["status"].split(), shown["statusText"])

    def test_the_open_jobs_own_failed_file_text_shows_its_error(self):
        self.write_job("097-own", stage="build")
        (self.job_dir("097-own") / "spec.md").write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        self.open_board()
        self.wait_for(CARDS, lambda cards: "097-own" in cards, "the card of 097-own")
        self.page(HOLD % "jobs/097-own/")
        self.click('[data-job="097-own"]')
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held text fetch of 097-own")
        (self.job_dir("097-own") / "spec.md").unlink()
        self.page("JSON.stringify(window.releaseHeld())")
        shown = self.wait_for(DRAWER, lambda d: "HTTP 404" in d["doc"], "the open file's 404 note")
        self.assertIn("jobs/097-own/spec.md: HTTP 404", shown["doc"])
        self.assertTrue(shown["num"].startswith("097-own"), shown["num"])

    def test_the_open_jobs_own_failed_endpoint_fetch_shows_its_error(self):
        self.write_job("097-own", stage="build")
        (self.job_dir("097-own") / "spec.md").write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        self.open_board()
        self.wait_for(CARDS, lambda cards: "097-own" in cards, "the card of 097-own")
        self.page(REJECT % "job/097-own.json")
        self.click('[data-job="097-own"]')
        shown = self.wait_for(DRAWER, lambda d: d["doc"], "the drawer's note")
        self.assertEqual(shown["doc"], "Failed to fetch")
        self.assertTrue(shown["num"].startswith("097-own"), shown["num"])

    def test_a_late_failure_on_the_previous_file_of_the_same_job_leaves_the_status_bar_alone(self):
        self.write_job("097-own", stage="build")
        spec = self.job_dir("097-own") / "spec.md"
        spec.write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        (self.job_dir("097-own") / "build.md").write_text("# Build\n\nThe build of 097-own.\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.page(WATCH)
        self.page(HOLD % "jobs/097-own/spec.md")
        self.wait_for(HELD, lambda h: h["held"] > 0, "a poll's held text fetch of spec.md")
        # The held file goes away before its fetch is let through, so the late answer is a 404.
        spec.unlink()
        self.click('[data-file="build.md"]')
        self.wait_for(DRAWER, lambda d: "The build of 097-own." in d["doc"], "the build file of 097-own")
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held fetches to settle")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to report if they would
        shown = self.page(DRAWER)
        self.assertEqual(shown["on"], ["build.md"])
        self.assertIn("The build of 097-own.", shown["doc"])
        self.assertEqual(self.page("JSON.stringify(window.sawError)"), "")
