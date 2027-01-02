"""Open the real dashboard over the fixture jobs and check what the drawer draws from GET /job/<id>.json:
the file dots, the start and end times, late answers from an earlier job or file, errors, and the verdict banner."""

import json
import shutil
import subprocess
import sys
import time
from datetime import datetime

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
# Records each banner the drawer draws from now on: its class, its text and the images in it.
BANNERS = ("(() => { const doc = document.getElementById('d-doc'); window.banners = []; window.ran = false;"
           " new MutationObserver(() => doc.querySelectorAll('.verdict').forEach((v) =>"
           " window.banners.push([v.className, v.textContent, v.querySelectorAll('img').length])))"
           ".observe(doc, {childList: true}); return JSON.stringify('recording') })()")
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
# Every fetch whose URL holds this text fails with window.failure as its message until that is null; counts the failures.
FAILING = ("(() => { const real = window.fetch; window.failure = %s; window.failures = 0;"
           " window.fetch = (url, opts) => { if (window.failure === null || !String(url).includes(%s)) return real(url, opts);"
           " window.failures++; return Promise.reject(new TypeError(window.failure)) };"
           " return JSON.stringify('failing') })()")
FAILURES = "JSON.stringify(window.failures)"
# Scrolls the document and keeps its elements, so a redraw shows as elements that left the page.
SCROLL = ("(() => { const doc = document.getElementById('d-doc'); window.kept = [...doc.children];"
          " doc.parentElement.scrollTop = 500; return JSON.stringify(doc.parentElement.scrollTop) })()")
# The document's notes, whether they come first, where it is scrolled to and whether its kept elements are all it has.
KEPT = ("(() => { const doc = document.getElementById('d-doc'); const notes = [...doc.querySelectorAll('.note')];"
        " const rest = [...doc.children].slice(notes.length);"
        " return JSON.stringify({notes: notes.map(n => n.textContent), top: doc.parentElement.scrollTop,"
        " first: notes.every((n, i) => doc.children[i] === n),"
        " same: rest.length === window.kept.length && rest.every((e, i) => e === window.kept[i])}) })()")
# Notes whether the status bar ever showed an error, however briefly.
WATCH = ("(() => { const bar = document.getElementById('status'); window.sawError = '';"
         " new MutationObserver(() => { if (bar.classList.contains('error')) window.sawError = bar.textContent })"
         ".observe(bar, {attributes: true, childList: true, subtree: true, characterData: true});"
         " return JSON.stringify('watching') })()")
SETTLED = "JSON.stringify(document.querySelector('.drawer').getAnimations().length > 0)"
# Notes each state of the drawer's header, file list and document from now on, so a late draw a poll redraws is still seen.
SEEN = ("(() => { window.seen = []; const look = () => window.seen.push({"
        "num: document.getElementById('d-num').textContent,"
        " on: [...document.querySelectorAll('#d-files button.file.on')].map(b => b.dataset.file),"
        " doc: document.getElementById('d-doc').textContent});"
        " const watch = new MutationObserver(look);"
        " ['d-num', 'd-files', 'd-doc'].forEach((id) => watch.observe(document.getElementById(id),"
        " {childList: true, subtree: true, characterData: true}));"
        " return JSON.stringify('recording') })()")
# The late answers the table crosses with its scenarios: the held fetch answers, finds its file gone, or fails.
LATE_ANSWERS = {"200": HOLD, "404": HOLD, "failure": FAIL}  # a 404 row also removes the held file or folder
# Each scenario holds one fetch, then moves the drawer on: to another job, or to another file of the same job.
LATE_SCENARIOS = {
    "switch_job_endpoint": {"held": "job/098-slow.json", "gone": "098-slow", "job": "099-fast",
                            "file": "spec.md", "earlier": "098-slow"},
    "switch_job_file_text": {"held": "jobs/098-slow/", "gone": "098-slow/spec.md", "job": "099-fast",
                             "file": "spec.md", "earlier": "098-slow"},
    "same_job_switch_file": {"held": "jobs/097-own/spec.md", "gone": "097-own/spec.md", "job": "097-own",
                             "file": "build.md", "earlier": "The spec of 097-own."},
}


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

    def test_the_header_shows_the_start_and_once_ended_the_end_time_as_dd_mm_yyyy_hh_mm_ss(self):
        # ISO strings with this machine's own UTC offset, so the local times read the same in any timezone.
        started = datetime(2026, 12, 24, 15, 4, 5).astimezone().isoformat()
        ended = datetime(2026, 12, 24, 16, 7, 8).astimezone().isoformat()
        self.write_job("096-ended", stage="merged", started=started, ended=ended)
        (self.job_dir("096-ended") / "issue.md").write_text("# Ended\n")
        self.write_job("097-running", stage="build", started=started)
        (self.job_dir("097-running") / "issue.md").write_text("# Running\n")
        self.open_board()
        both = "Started 24/12/2026 15:04:05 · Ended 24/12/2026 16:07:08"
        shown = self.open_drawer("096-ended", lambda d: d["times"] == both)
        self.assertNotRegex(shown["times"], "AM|PM")
        self.browse("press", "Escape")
        shown = self.open_drawer("097-running", lambda d: d["times"] != both)
        self.assertEqual(shown["times"], "Started 24/12/2026 15:04:05")

    def test_the_drawer_links_read_issue_pr_pr_tour_then_the_status_chip(self):
        self.write_job("098-links", stage="review", pr=12, pr_url="https://example.invalid/pull/12")
        (self.job_dir("098-links") / "issue.md").write_text("# Links\n")
        (self.job_dir("098-links") / "pr-tour").mkdir()
        (self.job_dir("098-links") / "pr-tour" / "tour-12.html").write_text("<p>tour</p>\n")
        self.fixtures["prs"]["12"] = {"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": False}
        self.save_fixtures()
        self.open_board()
        self.open_drawer("098-links")
        links = ("JSON.stringify([...document.getElementById('d-links').children]"
                 ".map(e => [e.tagName, e.textContent, e.getAttribute('href')]))")
        shown = self.wait_for(links, lambda l: len(l) == 4, "the drawer's link row")
        self.assertEqual(shown, [["A", "Issue #1", "https://example.invalid/issues/1"],
                                 ["A", "PR #12", "https://example.invalid/pull/12"],
                                 ["A", "PR Tour", "jobs/098-links/pr-tour/tour-12.html"],
                                 ["SPAN", "Mergeable", None]])

    def test_the_banner_takes_its_tone_from_the_server(self):
        (self.job_dir("008-approved") / "build.md").write_text("STATUS: BLOCKED\n\n## Blocked\nwhich colour?\n")
        self.open_board()
        self.open_drawer("008-approved")
        self.click('[data-file="build.md"]')
        shown = self.wait_for(DRAWER, lambda d: d["on"] == ["build.md"] and d["verdict"], "the build banner")
        self.assertEqual(shown["verdict"], [["verdict stop", "STATUS: BLOCKED"]])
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

    def test_a_first_line_rewritten_to_markup_between_the_two_fetches_is_drawn_as_text(self):
        self.write_job("096-flip", stage="review", round=1)
        review = self.job_dir("096-flip") / "round-1" / "review-code.md"
        review.parent.mkdir()
        review.write_text("VERDICT: PASS\n\nAll good.\n")
        self.open_board()
        self.open_drawer("096-flip", lambda d: d["verdict"] == [["verdict good", "VERDICT: PASS"]])
        self.page(BANNERS)
        self.page(HOLD % "review-code.md")
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held text fetch")
        markup = '<img src=x onerror="window.ran=true">'
        review.write_text(markup + "\n\nAll good.\n")
        self.page("JSON.stringify(window.releaseHeld())")
        banners = self.wait_for("JSON.stringify(window.banners)", lambda b: b, "a banner with the old tone")
        self.assertEqual(banners, [["verdict good", markup, 0]])
        self.wait_for(DRAWER, lambda d: d["verdict"] == [], "the next poll to clear the tone")
        self.assertFalse(self.page("JSON.stringify(window.ran)"))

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

    def test_a_file_click_in_a_removed_job_folder_keeps_the_highlight_on_the_shown_file(self):
        self.write_job("095-gone", stage="build")
        (self.job_dir("095-gone") / "spec.md").write_text("STATUS: READY\n\nThe spec of 095-gone.\n")
        (self.job_dir("095-gone") / "build.md").write_text("# Build\n\nThe build of 095-gone.\n")
        self.open_board()
        self.open_drawer("095-gone", lambda d: "The spec of 095-gone." in d["doc"])
        shutil.rmtree(self.job_dir("095-gone"))
        self.wait_for(CARDS, lambda cards: "095-gone" not in cards, "the card of 095-gone to leave the board")
        self.click('[data-file="build.md"]')
        time.sleep(4.5)  # the click's refresh and two polls, all quiet 404s
        shown = self.page(DRAWER)
        self.assertNotIn("error", shown["status"].split(), shown["statusText"])
        self.assertIn("The spec of 095-gone.", shown["doc"])
        self.assertEqual(shown["on"], ["spec.md"])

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

    def test_a_failed_file_click_shows_its_error_in_the_document(self):
        self.write_job("097-own", stage="build")
        (self.job_dir("097-own") / "spec.md").write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        (self.job_dir("097-own") / "build.md").write_text("# Build\n\nThe build of 097-own.\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.page(WATCH)
        self.page(REJECT % "jobs/097-own/build.md")
        self.click('[data-file="build.md"]')
        shown = self.wait_for(DRAWER, lambda d: "Failed to fetch" in d["doc"], "the failed click's note")
        self.assertEqual(shown["doc"], "Failed to fetch")
        time.sleep(2.5)  # a poll fails the same way; it must not reach the status bar either
        self.assertEqual(self.page(DRAWER)["on"], ["build.md"])
        self.assertEqual(self.page("JSON.stringify(window.sawError)"), "")

    def test_a_refresh_still_waiting_when_the_drawer_closes_draws_nothing(self):
        self.closed_while_waiting(HOLD)

    def test_a_failure_still_waiting_when_the_drawer_closes_draws_nothing(self):
        self.closed_while_waiting(FAIL)

    def closed_while_waiting(self, script):
        """Open 098-slow with its job fetch held, close the drawer, then let the held fetch answer."""
        self.write_job("098-slow", stage="build")
        (self.job_dir("098-slow") / "spec.md").write_text("STATUS: READY\n\nThe spec of 098-slow.\n")
        self.open_board()
        self.wait_for(CARDS, lambda cards: "098-slow" in cards, "the card of 098-slow")
        self.page(WATCH)
        self.page(script % "job/098-slow.json")
        self.click('[data-job="098-slow"]')
        self.wait_for(HELD, lambda h: h["held"] > 0, "a held fetch of job/098-slow.json")
        self.browse("press", "Escape")
        closed = self.page(DRAWER)
        self.page(SEEN)
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held fetches to settle")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to draw if they would
        self.assertEqual(self.page("JSON.stringify(window.seen)"), [])
        shown = self.page(DRAWER)
        self.assertEqual((shown["num"], shown["files"], shown["doc"]), (closed["num"], closed["files"], closed["doc"]))
        self.assertEqual(self.page("JSON.stringify(window.sawError)"), "")

    def test_the_next_good_poll_redraws_the_open_file_after_its_fetch_failed(self):
        self.write_job("097-own", stage="build")
        (self.job_dir("097-own") / "spec.md").write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.page(FAIL % "jobs/097-own/spec.md")
        self.wait_for(HELD, lambda h: h["held"] > 0, "a poll's held text fetch of spec.md")
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(DRAWER, lambda d: "Failed to fetch" in d["doc"], "the failed poll's note")
        shown = self.wait_for(DRAWER, lambda d: "Failed to fetch" not in d["doc"], "the failed poll's note to go")
        self.assertIn("The spec of 097-own.", shown["doc"])

    def test_a_failed_file_fetch_on_a_poll_keeps_the_text_and_its_scroll_position_under_one_note(self):
        self.failed_polls_keep_the_document("jobs/097-long/spec.md")

    def test_a_failed_job_fetch_on_a_poll_keeps_the_text_and_its_scroll_position_under_one_note(self):
        self.failed_polls_keep_the_document("job/097-long.json")

    def failed_polls_keep_the_document(self, url):
        """Open a long file, scroll it, fail each fetch of `url` for a few polls, then let the polls through."""
        self.write_job("097-long", stage="build")
        (self.job_dir("097-long") / "spec.md").write_text(
            "STATUS: READY\n\n" + "\n\n".join(f"Paragraph {n} of the spec." for n in range(200)) + "\n")
        self.open_board()
        self.open_drawer("097-long", lambda d: "Paragraph 199 of the spec." in d["doc"])
        self.page(WATCH)
        self.assertEqual(self.page(SCROLL), 500)
        self.page(FAILING % (json.dumps("First failure"), json.dumps(url)))
        shown = self.wait_for(KEPT, lambda k: k["notes"], "the failed poll's note")
        self.assertEqual(shown, {"notes": ["First failure"], "top": 500, "first": True, "same": True})
        self.page("JSON.stringify(window.failure = '<b>Second</b> failure')")
        shown = self.wait_for(KEPT, lambda k: k["notes"] != ["First failure"], "the second failure's note")
        self.assertEqual(shown, {"notes": ["<b>Second</b> failure"], "top": 500, "first": True, "same": True})
        self.assertEqual(self.page(DRAWER)["on"], ["spec.md"])
        self.page("JSON.stringify(window.failure = null)")
        shown = self.wait_for(KEPT, lambda k: not k["notes"], "the next good poll to remove the note")
        self.assertEqual(shown, {"notes": [], "top": 500, "first": True, "same": True})
        self.assertEqual(self.page("JSON.stringify(window.sawError)"), "")

    def fails_alone_until_a_good_poll(self, url, selector, drawn):
        """Click with `url` failing: the note stays alone through later failed polls, then a good poll draws `drawn`."""
        self.page(FAILING % (json.dumps("Failed to fetch"), json.dumps(url)))
        self.click(selector)
        self.wait_for(FAILURES, lambda n: n >= 3, "the click and two polls to fail")
        self.assertEqual(self.page(DRAWER)["doc"], "Failed to fetch")
        self.page("JSON.stringify(window.failure = null)")
        shown = self.wait_for(DRAWER, lambda d: "Failed to fetch" not in d["doc"], "the note to go")
        self.assertIn(drawn, shown["doc"])

    def test_a_failed_file_click_shows_the_note_alone_until_a_good_poll_draws_the_file(self):
        self.write_job("097-own", stage="build")
        (self.job_dir("097-own") / "spec.md").write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        (self.job_dir("097-own") / "build.md").write_text("# Build\n\nThe build of 097-own.\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.fails_alone_until_a_good_poll("jobs/097-own/build.md", '[data-file="build.md"]', "The build of 097-own.")

    def test_a_clicked_file_that_cannot_be_drawn_shows_the_note_alone_on_later_polls_too(self):
        self.write_job("097-own", stage="build")
        (self.job_dir("097-own") / "spec.md").write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        # Quotes nested this deep overflow the renderer's stack.
        (self.job_dir("097-own") / "build.md").write_text(">" * 20000 + "\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.page(SEEN)
        self.click('[data-file="build.md"]')
        seen = self.wait_for("JSON.stringify(window.seen)",
                             lambda s: len([d for d in s if d["on"] == ["build.md"]]) >= 3, "the click and two polls")
        shown = [d["doc"] for d in seen if d["on"] == ["build.md"]]
        self.assertEqual(set(shown), {"Maximum call stack size exceeded"})
        self.assertEqual(self.page(DRAWER)["verdict"], [])

    def test_a_file_that_cannot_be_drawn_after_the_open_one_is_deleted_shows_the_note_alone(self):
        self.write_job("097-own", stage="build")
        spec = self.job_dir("097-own") / "spec.md"
        spec.write_text("STATUS: READY\n\nThe spec of 097-own.\n")
        # Quotes nested this deep overflow the renderer's stack.
        (self.job_dir("097-own") / "build.md").write_text(">" * 20000 + "\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.page(SEEN)
        spec.unlink()
        seen = self.wait_for("JSON.stringify(window.seen)",
                             lambda s: len([d for d in s if d["on"] == ["build.md"]]) >= 3, "three polls on build.md")
        shown = {d["doc"] for d in seen if d["on"] == ["build.md"]}
        self.assertEqual(shown, {"Maximum call stack size exceeded"})
        self.assertEqual(self.page(DRAWER)["verdict"], [])

    def test_a_failed_card_open_after_another_job_shows_the_note_alone_until_a_good_poll_draws_the_file(self):
        for job_id in ("097-own", "098-next"):
            self.write_job(job_id, stage="build")
            (self.job_dir(job_id) / "spec.md").write_text(f"STATUS: READY\n\nThe spec of {job_id}.\n")
        self.open_board()
        self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
        self.browse("press", "Escape")
        self.fails_alone_until_a_good_poll("job/098-next.json", '[data-job="098-next"]', "The spec of 098-next.")

    def test_a_job_with_no_files_keeps_its_own_note_and_a_failed_poll_replaces_it_until_the_next_good_one(self):
        empty = "Intake hasn’t written anything yet."
        self.write_job("097-empty", stage="intake")
        self.open_board()
        self.click('[data-job="097-empty"]')
        self.wait_for(DRAWER, lambda d: d["doc"] == empty, "the empty job's note")
        time.sleep(2.5)  # a good poll with nothing to redraw
        self.assertEqual(self.page(DRAWER)["doc"], empty)
        self.page(FAILING % (json.dumps("Failed to fetch"), json.dumps("job/097-empty.json")))
        self.wait_for(FAILURES, lambda n: n >= 2, "two polls to fail")
        self.assertEqual(self.page(DRAWER)["doc"], "Failed to fetch")
        self.page("JSON.stringify(window.failure = null)")
        self.wait_for(DRAWER, lambda d: d["doc"] == empty, "the empty job's note again")

    def late_answer(self, answer, scenario):
        """Hold one fetch, move the drawer on to the scenario's job and file, then let the held fetch answer late."""
        row = LATE_SCENARIOS[scenario]
        for job_id in ("097-own",) if row["job"] == "097-own" else ("098-slow", "099-fast"):
            self.write_job(job_id, stage="build")
            (self.job_dir(job_id) / "spec.md").write_text(f"STATUS: READY\n\nThe spec of {job_id}.\n")
            (self.job_dir(job_id) / "build.md").write_text(f"# Build\n\nThe build of {job_id}.\n")
        current = f"The {row['file'].removesuffix('.md')} of {row['job']}."
        self.open_board()
        if row["job"] == "097-own":
            self.open_drawer("097-own", lambda d: "The spec of 097-own." in d["doc"])
            self.page(WATCH)
            self.page(LATE_ANSWERS[answer] % row["held"])
            self.wait_for(HELD, lambda h: h["held"] > 0, f"a poll's held fetch of {row['held']}")
            self.click(f'[data-file="{row["file"]}"]')
        else:
            self.wait_for(CARDS, lambda cards: "099-fast" in cards, "the cards of the two jobs")
            self.page(WATCH)
            self.page(LATE_ANSWERS[answer] % row["held"])
            self.click('[data-job="098-slow"]')
            self.wait_for(HELD, lambda h: h["held"] > 0, f"a held fetch of {row['held']}")
            # Open the second job while the first one's drawer is still waiting, the way a card click does.
            self.page("JSON.stringify(document.querySelector('[data-job=\"099-fast\"]').click() ?? 'clicked')")
        self.wait_for(DRAWER, lambda d: current in d["doc"], f"{row['file']} of {row['job']}")
        if answer == "404":  # the held file or folder goes away before its fetch is let through
            gone = self.job_dir(row["gone"])
            if gone.is_dir():
                shutil.rmtree(gone)
            else:
                gone.unlink()
        self.page(SEEN)
        held = self.page(HELD)["held"]
        self.page("JSON.stringify(window.releaseHeld())")
        self.wait_for(HELD, lambda h: h["settled"] >= held, "the held fetches to settle")
        time.sleep(1.5)  # the late calls finish after their fetch settles; give them time to draw if they would
        for shown in [*self.page("JSON.stringify(window.seen)"), self.page(DRAWER)]:
            self.assertTrue(shown["num"].startswith(row["job"]), shown["num"])
            self.assertEqual(shown["on"], [row["file"]])
            self.assertIn(current, shown["doc"])
            self.assertNotIn(row["earlier"], shown["doc"])
            self.assertNotIn("HTTP 404", shown["doc"])
            self.assertNotIn("Failed to fetch", shown["doc"])
        self.assertEqual(self.page("JSON.stringify(window.sawError)"), "")


# One test per row of {late answer} x {scenario}, so a failure names its row and each row starts from a clean page.
for _answer in LATE_ANSWERS:
    for _scenario in LATE_SCENARIOS:
        setattr(DashboardDrawerBrowserTest, f"test_a_late_{_answer}_on_{_scenario}_leaves_the_drawer_alone",
                lambda self, answer=_answer, scenario=_scenario: self.late_answer(answer, scenario))
