"""Open the real dashboard over the fixture jobs and archive and unarchive cards from the page: the buttons, the
/archived-jobs view, the view switch, the totals, a failed request and the archive's narrow layout."""

import json
import shutil
import subprocess
import sys
import time

from tests.git_env import clean_env
from tests.harness import SOURCE, Env

sys.path.insert(0, str(SOURCE / "factory"))
from lib.board import board

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
MISSING = ("agent-browser is not on PATH. Install it with `npm install -g agent-browser`, "
           "then run `agent-browser install`.")
CARDS = "JSON.stringify([...document.querySelectorAll('[data-job]')].map(c => c.dataset.job))"
# The aria-label of every button inside a card, keyed by card id.
BUTTONS = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
           " [...c.querySelectorAll('button')].map(b => b.getAttribute('aria-label'))])))")
# The card ids in the Done column, by its heading.
DONE = ("JSON.stringify([...document.querySelectorAll('.col')].filter(c => c.querySelector('h2').textContent === 'Done')"
        ".flatMap(c => [...c.querySelectorAll('[data-job]')].map(j => j.dataset.job)))")
TOTALS = "JSON.stringify(document.getElementById('totals').textContent)"
# The view switch: the archived count, each link's href, and the links marked as the view on screen.
SWITCH = ("JSON.stringify({count: document.querySelector('#view-archive .count').textContent,"
          " board: document.getElementById('view-board').href, archive: document.getElementById('view-archive').href,"
          " current: [...document.querySelectorAll('.views a')].filter(a => a.getAttribute('aria-current') === 'page')"
          ".map(a => a.id)})")
OPEN = "JSON.stringify(document.body.classList.contains('open'))"
STATUS = ("JSON.stringify({cls: document.getElementById('status').className,"
          " text: document.getElementById('status').textContent,"
          " bold: document.querySelectorAll('#status b').length})")
SECTIONS = ("JSON.stringify([...document.querySelectorAll('#board > section')].map(s =>"
            " [s.querySelector('h2').textContent, s.querySelector('.count').textContent]))")
ENDED = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
         " c.querySelector('.ended')?.textContent ?? null])))")
# Each archive card's top and width, and whether the page scrolls sideways.
LAYOUT = ("JSON.stringify({cards: [...document.querySelectorAll('[data-job]')].map(c => {"
          " const r = c.getBoundingClientRect(); return [Math.round(r.top), r.right <= window.innerWidth] }),"
          " scroll: document.documentElement.scrollWidth <= window.innerWidth})")
# The local date the page shows for the fixtures' ended time.
FIXTURE_ENDED = "JSON.stringify(new Date('2026-01-01T01:00:00Z').toLocaleDateString())"
# Whether each header item's text sits on one line (the tops of its text nodes' boxes lie within 8px, less than a
# line, as the switch's count is set in another font), and whether the page scrolls sideways.
HEADER = ("JSON.stringify({items: ['views', 'repo', 'totals', 'status'].map(name => {"
          " const walk = document.createTreeWalker(document.getElementById(name) || document.querySelector('.' + name),"
          " NodeFilter.SHOW_TEXT); const tops = [];"
          " while (walk.nextNode()) { const r = document.createRange(); r.selectNodeContents(walk.currentNode);"
          " tops.push(...[...r.getClientRects()].filter(b => b.width > 0).map(b => b.top)) }"
          " return [name, tops.length > 0 && Math.max(...tops) - Math.min(...tops) < 8] }),"
          " count: document.querySelector('#view-archive .count').textContent,"
          " totals: document.getElementById('totals').textContent,"
          " scroll: document.documentElement.scrollWidth <= window.innerWidth})")
# The server runs bin/job with Python: this one refuses every request with a message that holds HTML.
FAIL_JOB = "import sys\nsys.exit('job: <b>nope</b>')\n"
# Notes every write to the screen reader's element from now on, and reads the notes, its text and its elements.
RECORD = ("(() => { const el = document.getElementById('announce'); window.said = [];"
          " new MutationObserver(() => window.said.push(el.textContent)).observe(el,"
          " {childList: true, subtree: true, characterData: true}); return JSON.stringify('recording') })()")
SAID = ("(() => { const el = document.getElementById('announce');"
        " return JSON.stringify({said: window.said, text: el.textContent, elements: el.children.length}) })()")
# Holds every later board.json fetch forever, so only an archive or unarchive request can change the status line.
HOLD_POLL = ("(() => { const real = window.fetch;"
             " window.fetch = (url, opts) => String(url).startsWith('board.json') ? new Promise(() => {}) : real(url, opts);"
             " return JSON.stringify('holding') })()")
# Answers every archive POST itself: with a body that has no error field and this status, or as a network failure.
STUB_POST = ("(() => { const real = window.fetch;"
             " window.fetch = (url, opts) => !String(url).startsWith('archive/') ? real(url, opts)"
             " : %s ? Promise.resolve(new Response('<html>bad gateway</html>', {status: %s}))"
             " : Promise.reject(new TypeError('Failed to fetch'));"
             " return JSON.stringify('stubbed') })()")


class DashboardArchiveBrowserTest(Env):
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

    def eval(self, js):
        return json.loads(json.loads(self.browse("eval", js)))

    def wait_for(self, js, done, what):
        deadline = time.time() + 20
        while True:
            value = self.eval(js)
            if done(value):
                return value
            if time.time() > deadline:
                self.fail(f"timed out waiting for {what}: {value}")
            time.sleep(0.2)

    def serve(self):
        """Start the dashboard on the temp repo and return its page URL; only this server is stopped."""
        proc = subprocess.Popen([sys.executable, str(self.repo / "factory" / "bin" / "dashboard"), str(self.repo)],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        self.page = proc.stdout.readline().strip()
        self.base = self.page.rsplit("/", 1)[0]
        return self.page

    def open_board(self):
        self.browse("open", self.page)
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards")

    def open_archive(self, *ids):
        self.browse("open", self.base + "/archived-jobs")
        self.wait_for(CARDS, lambda c: set(c) == set(ids), f"the archive to show {ids}")

    def job_state(self, job_id):
        return json.loads((self.job_dir(job_id) / "job.json").read_text())

    def click(self, label):
        self.browse("click", f"button[aria-label='{label}']")

    def press_on(self, label, key):
        self.browse("focus", f"button[aria-label='{label}']")
        self.browse("press", key)

    def archive(self, job_id):
        self.click(f"Archive {job_id}")
        self.wait_for(CARDS, lambda c: job_id not in c, f"{job_id} to leave the board")

    def test_a_card_archived_from_the_board_unarchives_from_the_archive_back_into_done(self):
        self.serve()
        self.open_board()
        self.archive("010-merged")
        self.assertIn("archived", self.job_state("010-merged"))
        self.open_archive("010-merged")
        self.click("Unarchive 010-merged")
        self.wait_for(CARDS, lambda c: c == [], "010-merged to leave the archive")
        self.assertNotIn("archived", self.job_state("010-merged"))
        self.open_board()
        self.assertIn("010-merged", self.eval(DONE))

    def test_only_done_cards_have_an_archive_button_and_archive_cards_only_an_unarchive_one(self):
        self.serve()
        self.open_board()
        buttons = self.eval(BUTTONS)
        self.assertEqual({j: b for j, b in buttons.items() if b},
                         {"010-merged": ["Archive 010-merged"], "011-rejected": ["Archive 011-rejected"]})
        self.assertEqual(len(buttons), 12)
        self.assertEqual({j: e for j, e in self.eval(ENDED).items() if e is not None}, {})
        self.archive("011-rejected")
        self.open_archive("011-rejected")
        self.assertEqual(self.eval(BUTTONS), {"011-rejected": ["Unarchive 011-rejected"]})

    def test_the_board_total_drops_by_the_archived_cost_and_the_archive_counts_only_its_jobs(self):
        self.serve()
        self.open_board()
        before = self.wait_for(TOTALS, lambda t: "$" in t, "the totals line")
        cost = lambda line: float(line.split("$")[1].split(" ")[0])
        self.archive("010-merged")
        after = self.wait_for(TOTALS, lambda t: t != before, "the totals to change")
        self.assertAlmostEqual(cost(before) - cost(after), 5.00, places=2)
        self.open_archive("010-merged")
        self.wait_for(TOTALS, lambda t: t == "1 archived · $5.00 API-equivalent · 1.2M tokens", "the archive's totals")

    def test_an_archive_card_links_its_pr_tour_and_a_card_without_one_does_not(self):
        self.write_job("096-no-tour", stage="merged", pr=96, ended="2026-01-02T00:00:00Z",
                       archived="2026-02-01T00:00:00Z")
        self.serve()
        self.open_board()
        self.archive("010-merged")
        self.open_archive("010-merged", "096-no-tour")
        tours = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
                 " [...c.querySelectorAll('.links a')].filter(a => a.textContent === 'PR Tour')"
                 ".map(a => a.getAttribute('href'))])))")
        self.assertEqual(self.eval(tours), {"010-merged": ["jobs/010-merged/pr-tour/tour-10.html"], "096-no-tour": []})

    def test_an_archive_card_and_the_archive_totals_show_euro_with_a_rate(self):
        path = self.repo / "factory" / "config.json"
        self.set_config(dashboard={**json.loads(path.read_text()).get("dashboard", {}), "eur_per_usd": 0.8})
        self.serve()
        self.open_board()
        self.archive("010-merged")
        self.open_archive("010-merged")
        self.wait_for(TOTALS, lambda t: t == "1 archived · €4.00 API-equivalent · 1.2M tokens", "the archive's totals")
        cost = ("JSON.stringify([...document.querySelectorAll('[data-job=\"010-merged\"] .meta > span')]"
                ".map(s => s.textContent).filter(t => /^[€$]/.test(t)))")
        self.assertEqual(self.eval(cost), ["€4.00"])

    def test_enter_archives_and_space_unarchives_and_neither_opens_the_drawer(self):
        self.serve()
        self.open_board()
        self.press_on("Archive 010-merged", "Enter")
        self.wait_for(CARDS, lambda c: "010-merged" not in c, "010-merged to leave the board")
        self.assertFalse(self.eval(OPEN))
        self.open_archive("010-merged")
        self.press_on("Unarchive 010-merged", "Space")
        self.wait_for(CARDS, lambda c: c == [], "010-merged to leave the archive")
        self.assertFalse(self.eval(OPEN))
        self.assertNotIn("archived", self.job_state("010-merged"))

    def test_a_button_click_opens_no_drawer_and_a_title_click_does_in_both_views(self):
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)  # the click must not move the card
        self.serve()
        self.open_board()
        self.click("Archive 011-rejected")
        self.wait_for(STATUS, lambda s: "error" in s["cls"], "the failed request on the status line")
        self.assertFalse(self.eval(OPEN))
        self.browse("click", "[data-job='011-rejected'] .feature")
        self.wait_for(OPEN, lambda o: o, "the drawer to open")
        self.browse("press", "Escape")
        for job_id in ("010-merged", "011-rejected"):
            data = self.job_state(job_id)
            data["archived"] = "2026-02-01T00:00:00Z"
            (self.job_dir(job_id) / "job.json").write_text(json.dumps(data))
        self.open_archive("010-merged", "011-rejected")
        self.click("Unarchive 010-merged")
        self.wait_for(STATUS, lambda s: "error" in s["cls"], "the failed request on the status line")
        self.assertFalse(self.eval(OPEN))
        self.browse("click", "[data-job='010-merged'] .feature")
        self.wait_for(OPEN, lambda o: o, "the drawer to open")

    def test_a_failed_request_shows_its_escaped_message_through_later_polls(self):
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)
        self.serve()
        self.open_board()
        self.click("Archive 010-merged")
        status = self.wait_for(STATUS, lambda s: "nope" in s["text"], "the server's message")
        self.assertEqual((status["cls"], status["bold"]), ("status error", 0))
        self.assertIn("<b>nope</b>", status["text"])
        time.sleep(4.5)  # more than two polls
        self.assertEqual(self.eval(STATUS), status)
        self.assertIn("010-merged", self.eval(CARDS))
        self.assertNotIn("archived", self.job_state("010-merged"))

    def test_the_view_switch_links_both_views_counts_the_archive_and_marks_the_view_on_screen(self):
        self.serve()
        self.open_board()
        switch = self.wait_for(SWITCH, lambda s: s["current"], "the switch to mark the board")
        self.assertEqual((switch["count"], switch["current"]), ("0", ["view-board"]))
        self.archive("010-merged")
        switch = self.wait_for(SWITCH, lambda s: s["count"] == "1", "the count of one archived job")
        self.assertEqual((switch["archive"], switch["current"]), (self.base + "/archived-jobs", ["view-board"]))
        self.browse("click", "#view-archive")
        self.wait_for(CARDS, lambda c: c == ["010-merged"], "the archive's card")
        switch = self.wait_for(SWITCH, lambda s: s["current"] == ["view-archive"], "the switch to mark the archive")
        self.assertEqual((switch["board"], switch["count"]), (self.page, "1"))
        self.assertTrue(self.page.endswith("/dashboard.html"), self.page)

    def test_the_archive_is_one_section_of_cards_with_their_end_date_and_the_drawer_opens_there(self):
        self.serve()
        self.open_archive()
        self.assertEqual(self.eval(SECTIONS), [["Archived", ""]])
        self.assertEqual(self.eval("JSON.stringify(document.querySelector('#board .empty').textContent)"), "—")
        self.open_board()
        self.archive("010-merged")
        self.archive("011-rejected")
        self.open_archive("010-merged", "011-rejected")
        self.assertEqual(self.eval(SECTIONS), [["Archived", "2"]])
        ended = f"ended {self.eval(FIXTURE_ENDED)}"
        self.assertEqual(self.eval(ENDED), {"010-merged": ended, "011-rejected": ended})
        self.browse("click", "[data-job='011-rejected'] .feature")
        self.wait_for("JSON.stringify(document.getElementById('d-title').textContent)",
                      lambda t: t == "Fixture job rejected", "the drawer title")
        self.assertTrue(self.eval(OPEN))

    def test_the_archive_shows_one_card_per_row_at_360px_and_more_at_1280px(self):
        self.serve()
        self.open_board()
        self.archive("010-merged")
        self.archive("011-rejected")
        self.browse("set", "viewport", "1280", "800")
        self.open_archive("010-merged", "011-rejected")
        wide = self.eval(LAYOUT)
        self.assertEqual(wide["cards"][0][0], wide["cards"][1][0], wide)
        self.browse("set", "viewport", "360", "800")
        narrow = self.wait_for(LAYOUT, lambda l: l["cards"][0][0] != l["cards"][1][0], "one card per row")
        self.assertEqual([fits for _, fits in narrow["cards"]], [True, True])
        self.assertTrue(narrow["scroll"], narrow)

    def test_a_failure_shows_at_once_and_the_next_request_clears_it_when_it_starts(self):
        real_job = (self.repo / "factory" / "bin" / "job").read_text()
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)
        self.serve()
        self.open_board()
        self.eval(HOLD_POLL)
        self.click("Archive 010-merged")
        self.wait_for(STATUS, lambda s: "nope" in s["text"] and s["cls"] == "status error",
                      "the error from the request itself, with the poll held")
        (self.repo / "factory" / "bin" / "job").write_text(real_job)
        self.click("Archive 011-rejected")
        status = self.eval(STATUS)
        self.assertNotIn("nope", status["text"])
        self.assertEqual(status["cls"], "status")

    def test_a_success_after_a_failure_puts_the_normal_line_back_on_the_next_poll(self):
        real_job = (self.repo / "factory" / "bin" / "job").read_text()
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)
        self.serve()
        self.open_board()
        self.click("Archive 010-merged")
        self.wait_for(STATUS, lambda s: "nope" in s["text"], "the server's message")
        (self.repo / "factory" / "bin" / "job").write_text(real_job)
        self.click("Archive 011-rejected")
        self.wait_for(CARDS, lambda c: "011-rejected" not in c, "011-rejected to leave the board")
        self.wait_for(STATUS, lambda s: s["cls"] == "status" and s["text"].startswith("jobs/ · "), "the normal line")
        time.sleep(2.5)  # one more poll keeps it
        self.assertEqual(self.eval(STATUS)["cls"], "status")

    def test_an_answer_with_no_error_shows_its_http_status_and_a_network_failure_its_message(self):
        self.serve()
        self.open_board()
        for stub, shown in (("true", "HTTP 502"), ("false", "Failed to fetch")):
            with self.subTest(shown=shown):
                self.open_board()
                self.eval(STUB_POST % (stub, 502))
                self.click("Archive 010-merged")
                status = self.wait_for(STATUS, lambda s: s["cls"] == "status error", "the error")
                self.assertEqual(status["text"], shown)

    def test_the_archive_lists_newest_ended_first_and_a_job_with_no_end_shows_no_date(self):
        self.write_job("020-older", stage="merged", ended="2026-01-01T00:00:00Z", archived="2026-04-01T00:00:00Z")
        self.write_job("021-newer", stage="merged", ended="2026-03-01T00:00:00Z", archived="2026-04-01T00:00:00Z")
        self.write_job("022-no-end", stage="rejected", ended=None, archived="2026-04-01T00:00:00Z")
        self.serve()
        self.open_archive("020-older", "021-newer", "022-no-end")
        cards = self.eval(CARDS)
        self.assertLess(cards.index("021-newer"), cards.index("020-older"), cards)
        self.assertIsNone(self.eval(ENDED)["022-no-end"])

    def test_the_status_line_names_every_board_problem(self):
        for job_id in ("095-broken", "096-broken"):
            (self.repo / "factory" / "jobs" / job_id).mkdir()
            (self.repo / "factory" / "jobs" / job_id / "job.json").write_text("{")
        problems = board(self.repo / "factory" / "jobs")["problems"]
        self.assertEqual(len(problems), 2, problems)
        self.serve()
        self.open_board()
        self.wait_for(STATUS, lambda s: s == {"cls": "status error", "text": " · ".join(problems), "bold": 0},
                      "both problems on the status line")

    def test_the_header_items_stay_on_one_line_each_on_a_phone(self):
        self.serve()
        for width in ("360", "390"):
            with self.subTest(width=width):
                self.browse("set", "viewport", width, "800")
                self.open_board()
                header = self.wait_for(HEADER, lambda h: "running" in h["totals"], "the board's totals")
                # At 360px the total, which ends in "tokens", wraps at its spaces as the phone layout lets it.
                self.assertEqual(header["items"], [["views", True], ["repo", True], ["totals", width != "360"],
                                                   ["status", True]], header)
                self.assertTrue(header["scroll"], header)

    def test_a_long_archive_total_does_not_scroll_the_phone_page_sideways(self):
        for n in range(30):
            self.write_job(f"{100 + n}-old", stage="merged", ended="2026-01-01T00:00:00Z",
                           archived="2026-04-01T00:00:00Z", cost_usd=41.5,
                           tokens={"input": 1000, "output": 50000, "cache_write": 200000, "cache_read": 1500000})
        self.serve()
        for width in ("360", "390"):
            with self.subTest(width=width):
                self.browse("set", "viewport", width, "800")
                self.browse("open", self.base + "/archived-jobs")
                header = self.wait_for(HEADER, lambda h: "archived" in h["totals"], "the archive's totals")
                self.assertEqual(header["totals"], "30 archived · $1245.00 API-equivalent · 52.5M tokens")
                self.assertTrue(header["scroll"], header)

    def test_the_view_switch_stays_on_one_line_beside_a_long_repo_name(self):
        config = self.repo / "factory" / "config.json"
        data = json.loads(config.read_text()) if config.exists() else {}
        data["name"] = "an-owner/" + "-".join(["a-very-long-repository-name"] * 4)
        config.write_text(json.dumps(data))
        self.serve()
        self.browse("set", "viewport", "800", "800")
        self.open_board()
        header = self.wait_for(HEADER, lambda h: "running" in h["totals"], "the board's totals")
        self.assertEqual(header["items"][0], ["views", True], header)

    def test_a_failed_request_is_announced_as_text_once_and_the_next_request_announces_it_again(self):
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)
        self.serve()
        self.open_board()
        self.eval(RECORD)
        self.eval(HOLD_POLL)
        self.click("Archive 010-merged")
        said = self.wait_for(SAID, lambda s: s["text"], "the failure in the screen reader's element")
        self.assertEqual(said, {"said": ["<b>nope</b>"], "text": "<b>nope</b>", "elements": 0})
        self.click("Archive 010-merged")
        said = self.wait_for(SAID, lambda s: len(s["said"]) >= 3, "the second failure")
        self.assertEqual(said["said"], ["<b>nope</b>", "", "<b>nope</b>"])

    def test_a_failed_request_is_exposed_to_assistive_technology_as_a_status_outside_the_drawer(self):
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)
        self.serve()
        self.open_board()
        self.eval(RECORD)
        self.click("Archive 010-merged")
        self.wait_for(SAID, lambda s: s["text"], "the failure in the screen reader's element")
        # The accessibility tree, which lists no element that is hidden from it.
        self.assertRegex(self.browse("snapshot"), r'- status\b.*\n\s+- StaticText "<b>nope</b>"')
        self.assertTrue(self.eval("JSON.stringify(document.getElementById('announce').closest('#overlay') === null)"))

    def test_a_failed_request_that_stays_on_screen_is_not_announced_again_by_later_polls(self):
        (self.repo / "factory" / "bin" / "job").write_text(FAIL_JOB)
        self.serve()
        self.open_board()
        self.eval(RECORD)
        self.click("Archive 010-merged")
        self.wait_for(SAID, lambda s: s["text"], "the failure in the screen reader's element")
        time.sleep(4.5)  # more than two polls
        self.assertEqual(self.eval(SAID)["said"], ["<b>nope</b>"])

    def test_the_normal_line_empties_the_announced_error_and_is_never_announced(self):
        broken = self.repo / "factory" / "jobs" / "095-broken"
        broken.mkdir()
        (broken / "job.json").write_text("{")
        self.serve()
        self.open_board()
        self.wait_for("JSON.stringify(document.getElementById('announce').textContent)",
                      lambda t: "095-broken" in t, "the board's problem in the screen reader's element")
        self.eval(RECORD)
        shutil.rmtree(broken)
        self.wait_for(STATUS, lambda s: s["cls"] == "status", "the normal line")
        time.sleep(4.5)  # two more normal lines, each with a new time
        self.assertEqual(self.eval(SAID), {"said": [""], "text": "", "elements": 0})

    def test_the_tab_title_names_the_archive_and_the_board_keeps_its_own_at_the_root_too(self):
        self.serve()
        title = "JSON.stringify(document.title)"
        self.open_archive()
        self.assertEqual(self.eval(title), "Archive · Software Factory")
        self.open_board()
        self.assertEqual(self.eval(title), "Software Factory")
        self.browse("open", self.base + "/")
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards at the root")
        self.assertEqual(self.eval(title), "Software Factory")
