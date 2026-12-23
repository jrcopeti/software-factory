"""Open the real dashboard over the fixture jobs and check what it draws from board.json: badge colours, totals, the
markers that tell each card state apart without colour, the bundled font, the icon buttons and the open card."""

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
# Each card's builder row (B) as [chip text, its colour class], keyed by job id.
BADGES = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
          " [...c.querySelectorAll('.round')].filter(r => r.querySelector('.r').textContent === 'B')"
          ".flatMap(r => [...r.querySelectorAll('.chip')]).map(ch => [ch.textContent,"
          " ['PASS', 'bad', 'stage-run'].find(k => ch.classList.contains(k)) || ''])])))")
TOTALS = "JSON.stringify(document.getElementById('totals').textContent)"
CARDS = "JSON.stringify([...document.querySelectorAll('[data-job]')].map(c => c.dataset.job))"
# Each card's meta spans as [text, title], keyed by job id.
META = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
        " [...c.querySelectorAll('.meta > span')].map(s => [s.textContent, s.title])])))")
# What tells a card's state apart without colour, keyed by job id: the pulse's role and name, the flag, the hint line,
# the buttons' names, the title's line-through and the card's opacity.
MARKERS = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job, {"
           " pulse: c.querySelector('.pulse') && [c.querySelector('.pulse').getAttribute('role'),"
           " c.querySelector('.pulse').getAttribute('aria-label')],"
           " flag: c.querySelector('.flag')?.textContent ?? null, hint: !!c.querySelector('.hint'),"
           " buttons: [...c.querySelectorAll('button')].map(b => b.getAttribute('aria-label')),"
           " strike: getComputedStyle(c.querySelector('.feature')).textDecorationLine,"
           " opacity: getComputedStyle(c).opacity}])))")
# Whether DM Sans is loaded, and the origin of every resource the page fetched.
FONT = ("JSON.stringify({font: document.fonts.check('14px \"DM Sans\"'), page: location.origin,"
        " resources: performance.getEntriesByType('resource').map(e => [new URL(e.name).origin, new URL(e.name).pathname])})")
# Every icon button's name, title, whether it holds an svg, and its trimmed text.
ICONS = ("JSON.stringify([...document.querySelectorAll('.icon-btn')].map(b => ({name: b.getAttribute('aria-label'),"
         " title: b.title, svg: !!b.querySelector('svg'), text: b.textContent.trim(), close: b.matches('.close')})))")
# The ids of the cards marked open, and the drawer's state.
OPEN = ("JSON.stringify({cards: [...document.querySelectorAll('.card.open')].map(c => c.dataset.job),"
        " state: document.querySelector('.drawer').dataset.state ?? null,"
        " title: document.getElementById('d-title').textContent})")
# The drawer's state and whether its top line is a gradient.
DRAWER_STATE = ("JSON.stringify({state: document.querySelector('.drawer').dataset.state ?? null,"
                " title: document.getElementById('d-title').textContent,"
                " line: getComputedStyle(document.querySelector('.drawer'), '::before').backgroundImage})")
# The fixture card of each state.
STATES = ("001-intake", "008-approved", "009-needs-human", "002-needs-info", "010-merged", "011-rejected")


class DashboardBoardBrowserTest(Env):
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
        blocked = self.write_job("096-blocked", stage="review", cost_usd=0.25)
        (self.job_dir(blocked["id"]) / "build.md").write_text("BLOCKED: the spec contradicts itself\n")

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

    def open_board(self, system=None):
        """Open the board, under the system theme `system` when one is given."""
        proc = subprocess.Popen([sys.executable, str(self.repo / "factory" / "bin" / "dashboard"), str(self.repo)],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        if system:
            self.browse("set", "media", system)
        self.browse("open", proc.stdout.readline().strip())

    def test_builder_and_prose_badges_take_the_colour_of_their_state(self):
        self.open_board()
        badges = self.wait_for(BADGES, lambda b: "096-blocked" in b, "the card of 096-blocked")
        self.assertEqual(badges["006-review"], [["builder", "PASS"]])
        self.assertEqual(badges["096-blocked"], [["builder", "bad"]])
        self.assertEqual(badges["004-build"], [["builder", "stage-run"]])
        self.assertEqual(badges["005-prose"], [["prose", "stage-run"]])
        self.assertEqual(badges["001-intake"], [])

    def test_a_card_shows_its_tokens_after_the_cost_and_a_job_without_tokens_shows_none(self):
        self.open_board()
        meta = self.wait_for(META, lambda m: "010-merged" in m, "the card of 010-merged")
        texts = [text for text, _ in meta["010-merged"]]
        self.assertEqual(texts[texts.index("$5.00") + 1], "1.2M tok")
        self.assertIn(["1.2M tok", "input 1,000 · output 33,567 · cache write 200,000 · cache read 1,000,000"],
                      meta["010-merged"])
        intake = [text for text, _ in meta["001-intake"]]
        self.assertTrue(any(text.startswith("$") for text in intake), intake)
        self.assertFalse(any("tok" in text for text in intake), intake)

    def test_the_token_figure_switches_unit_at_1000_and_at_999950(self):
        figures = {"090-zero": (0, "0 tok"), "091-999": (999, "999 tok"), "092-1000": (1000, "1.0k tok"),
                   "093-999949": (999_949, "999.9k tok"), "094-999950": (999_950, "1.0M tok")}
        for job_id, (total, _) in figures.items():
            self.write_job(job_id, stage="merged", cost_usd=1.0,
                           tokens={"input": total, "output": 0, "cache_write": 0, "cache_read": 0})
        self.open_board()
        meta = self.wait_for(META, lambda m: all(j in m for j in figures), "the token test cards")
        for job_id, (_, figure) in figures.items():
            with self.subTest(job=job_id):
                texts = [text for text, _ in meta[job_id]]
                self.assertEqual(texts[texts.index("$1.00") + 1], figure)

    def test_totals_count_the_live_jobs_and_sum_their_cost(self):
        result = board(self.repo / "factory" / "jobs")
        jobs = result["jobs"]
        running = sum(j["live"] for j in jobs)
        self.assertEqual(running, 7)  # the six live fixture jobs and 096-blocked
        self.assertEqual(result["tokens"], 1_234_567)  # only 010-merged has tokens
        expected = f"{running} running · ${sum(j['cost'] for j in jobs):.2f} API-equivalent · 1.2M tok"
        self.open_board()
        self.wait_for(TOTALS, lambda t: t == expected, f"the totals line {expected!r}")

    def test_each_card_state_has_markers_of_its_own_in_both_themes(self):
        for system in ("dark", "light"):
            with self.subTest(theme=system):
                self.open_board(system)
                markers = self.wait_for(MARKERS, lambda m: all(j in m for j in STATES), "the cards of every state")
                self.assertEqual(markers["001-intake"]["pulse"], ["img", "running"])
                self.assertEqual((markers["008-approved"]["flag"], markers["008-approved"]["hint"]), ("MERGE IT", True))
                self.assertEqual((markers["009-needs-human"]["flag"], markers["009-needs-human"]["hint"]),
                                 ("your call", True))
                self.assertEqual(markers["002-needs-info"]["flag"], "asked author")
                self.assertEqual(markers["010-merged"]["buttons"], ["Archive 010-merged"])
                self.assertEqual(markers["010-merged"]["opacity"], "1")
                self.assertEqual((markers["011-rejected"]["flag"], markers["011-rejected"]["strike"]),
                                 ("rejected", "line-through"))
                sets = {j: json.dumps({k: v for k, v in markers[j].items() if k != "opacity"}) for j in STATES}
                self.assertEqual(len(set(sets.values())), len(STATES), sets)

    def test_the_bundled_font_loads_and_every_resource_comes_from_the_page_s_own_server(self):
        self.open_board()
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards")
        shown = self.wait_for(FONT, lambda f: f["font"], "DM Sans to load")
        self.assertIn([shown["page"], "/dashboard/dm-sans-latin.woff2"], shown["resources"])
        self.assertEqual({origin for origin, _ in shown["resources"]}, {shown["page"]}, shown["resources"])

    def test_every_icon_button_holds_an_svg_and_is_named_by_its_title(self):
        self.open_board()
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards")
        self.browse("click", "[data-job='010-merged'] .feature")
        self.wait_for(OPEN, lambda o: o["title"] == "Fixture job merged", "the drawer of 010-merged")
        buttons = self.eval(ICONS)
        names = [b["name"] for b in buttons]
        for name in ("Archive 010-merged", "Archive 011-rejected", "Close"):
            self.assertIn(name, names)
        # The toggle's name depends on the browser's colour scheme, which differs between machines.
        self.assertEqual(len({"Switch to light theme", "Switch to dark theme"} & set(names)), 1, names)
        for button in buttons:
            with self.subTest(name=button["name"]):
                self.assertEqual(button["name"], button["title"])
                self.assertTrue(button["svg"])
        self.assertEqual([b["text"] for b in buttons if b["close"]], [""])

    def test_the_card_the_drawer_shows_is_open_until_the_drawer_closes(self):
        self.open_board()
        self.wait_for(CARDS, lambda c: "008-approved" in c, "the board's cards")
        self.browse("click", "[data-job='008-approved'] .feature")
        shown = self.wait_for(OPEN, lambda o: o["cards"], "the card to be marked open")
        self.assertEqual((shown["cards"], shown["state"]), (["008-approved"], "approved"))
        self.write_job("097-new", stage="intake", cost_usd=0.1)
        self.wait_for(CARDS, lambda c: "097-new" in c, "the board to redraw with a new card")
        self.assertEqual(self.eval(OPEN)["cards"], ["008-approved"])
        self.browse("press", "Escape")
        self.assertEqual(self.eval(OPEN)["cards"], [])

    def test_the_drawer_takes_the_state_of_each_card_it_opens_and_none_from_a_card_without_one(self):
        self.open_board()
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards")
        # Enter on a focused card opens its drawer even while another card's drawer covers the board.
        for job_id, title, state in (("001-intake", "Fixture job intake", "live"),
                                     ("009-needs-human", "Fixture job needs-human", "needs-human"),
                                     ("002-needs-info", "Fixture job needs-info", "needs-info"),
                                     ("008-approved", "Fixture job approved", "approved"),
                                     ("010-merged", "Fixture job merged", None)):
            with self.subTest(job=job_id):
                self.browse("focus", f"[data-job='{job_id}']")
                self.browse("press", "Enter")
                shown = self.wait_for(DRAWER_STATE, lambda d: d["title"] == title, f"the drawer of {job_id}")
                self.assertEqual(shown["state"], state)
                if state:
                    self.assertTrue(shown["line"].startswith("linear-gradient("), shown)
                else:
                    self.assertEqual(shown["line"], "none", shown)
