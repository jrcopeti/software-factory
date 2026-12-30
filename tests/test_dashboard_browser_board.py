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
         " title: b.title, svg: !!b.querySelector('svg'), text: b.textContent.trim(), close: b.matches('.close'),"
         " currency: b.id === 'currency-toggle'})))")
# The ids of the cards marked open, and the drawer's state.
OPEN = ("JSON.stringify({cards: [...document.querySelectorAll('.card.open')].map(c => c.dataset.job),"
        " state: document.querySelector('.drawer').dataset.state ?? null,"
        " title: document.getElementById('d-title').textContent})")
# The drawer's state and whether its top line is a gradient.
DRAWER_STATE = ("JSON.stringify({state: document.querySelector('.drawer').dataset.state ?? null,"
                " title: document.getElementById('d-title').textContent,"
                " line: getComputedStyle(document.querySelector('.drawer'), '::before').backgroundImage})")
# Each item of a card's link row as [tag, text, href], keyed by job id.
LINKS = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
         " [...c.querySelector('.links').children].map(e => [e.tagName, e.textContent, e.getAttribute('href')])])))")
# What shows in each currency: the totals, 010-merged's cost, the drawer header and the toggle's text, name and title.
MONEY = ("JSON.stringify((() => { const t = document.getElementById('currency-toggle'); return {"
         " totals: document.getElementById('totals').textContent,"
         " card: [...document.querySelectorAll('[data-job=\"010-merged\"] .meta > span')].map(s => s.textContent)"
         ".find(x => /^[€$]/.test(x)),"
         " drawer: document.getElementById('d-num').textContent, hidden: t.hidden, shown: getComputedStyle(t).display,"
         " text: t.textContent, name: t.getAttribute('aria-label'), title: t.title} })())")
# Each round row's chips (not the builder row) as [label, has stage-run, animation-name], keyed by job id.
WORKING = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
           " [...c.querySelectorAll('.round')].filter(r => /^R\\d+$/.test(r.querySelector('.r').textContent))"
           ".flatMap(r => [...r.querySelectorAll('.chip')]).map(ch => [ch.textContent, ch.classList.contains('stage-run'),"
           " getComputedStyle(ch).animationName])])))")
# Makes every use of localStorage throw, as blocked storage does.
BLOCK_STORAGE = ("Object.defineProperty(window, 'localStorage',"
                 " {get() { throw new DOMException('blocked', 'SecurityError') }})\n")
RATE = 0.8
# Whether the drawer is open or still sliding.
SLIDING = ("JSON.stringify(document.body.classList.contains('open')"
           " || document.querySelector('.drawer').getAnimations().length > 0)")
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

    def open_board(self, system=None, *launch):
        """Open the board, under the system theme `system` when one is given; `launch` are browser flags."""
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
        self.browse(*launch, "open", proc.stdout.readline().strip())

    def set_rate(self, rate=RATE):
        """Write dashboard.eur_per_usd into the temp repo's config, which the harness leaves without one."""
        path = self.repo / "factory" / "config.json"
        self.set_config(dashboard={**json.loads(path.read_text()).get("dashboard", {}), "eur_per_usd": rate})

    def links_job(self, job_id="098-links", issue=1, pr=12):
        """A review job with an issue, a PR whose status gh answers, and a PR tour file."""
        self.write_job(job_id, stage="review", issue=issue, pr=pr, pr_url=f"https://example.invalid/pull/{pr}")
        (self.job_dir(job_id) / "pr-tour").mkdir()
        (self.job_dir(job_id) / "pr-tour" / f"tour-{pr}.html").write_text("<p>tour</p>\n")
        self.fixtures["prs"][str(pr)] = {"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": False}
        self.save_fixtures()

    def cost_sum(self):
        return sum(j["cost"] for j in board(self.repo / "factory" / "jobs")["jobs"])

    def open_drawer(self, job_id, title):
        self.browse("click", f"[data-job='{job_id}'] .feature")
        self.wait_for(OPEN, lambda o: o["title"] == title, f"the drawer of {job_id}")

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
        self.assertEqual(texts[texts.index("$5.00") + 1], "1.2M")
        self.assertIn(["1.2M", "input 1,000 · output 33,567 · cache write 200,000 · cache read 1,000,000"],
                      meta["010-merged"])
        intake = [text for text, _ in meta["001-intake"]]
        self.assertTrue(any(text.startswith("$") for text in intake), intake)
        self.assertFalse(any(title.startswith("input ") for _, title in meta["001-intake"]), meta["001-intake"])

    def test_the_brain_line_shows_its_count_and_has_no_title(self):
        self.write_job("097-brain", stage="build", brain={"commit": "abcdef0123", "files": ["a.md", "b.md", "c.md"],
                                                          "applies": ["a.md"], "added": ["n.md"]})
        self.open_board()
        lines = ("JSON.stringify([...document.querySelectorAll('[data-job=\"097-brain\"] .meta')]"
                 ".filter(m => m.textContent.startsWith('brain @'))"
                 ".map(m => [m.textContent, m.hasAttribute('title'), !!m.querySelector('[title]')]))")
        shown = self.wait_for(lines, lambda found: found, "the brain line of 097-brain")
        self.assertEqual(shown, [["brain @ abcdef0, 2 files used", False, False]])

    def test_markup_in_the_brain_line_shows_as_text_and_every_card_is_drawn(self):
        self.write_job("097-brain", stage="build", brain={"commit": "<!--abc", "applies": ["a.md"], "added": []})
        self.open_board()
        meta = self.wait_for(META, lambda m: "097-brain" in m, "the card of 097-brain")
        self.assertIn("brain @ <!--abc, 1 file used", [text for text, _ in meta["097-brain"]])
        self.assertEqual(set(meta), {j["id"] for j in board(self.repo / "factory" / "jobs")["jobs"]})

    def test_the_token_figure_switches_unit_at_1000_and_at_999950(self):
        figures = {"090-zero": (0, "0"), "091-999": (999, "999"), "092-1000": (1000, "1.0k"),
                   "093-999949": (999_949, "999.9k"), "094-999950": (999_950, "1.0M")}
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
        self.assertEqual(running, 8)  # the seven live fixture jobs and 096-blocked
        self.assertEqual(result["tokens"], 1_234_567)  # only 010-merged has tokens
        expected = f"{running} running · ${sum(j['cost'] for j in jobs):.2f} API-equivalent · 1.2M tokens"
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
        # The currency toggle shows a symbol, not an svg.
        self.assertEqual([b["text"] for b in buttons if b["currency"]], ["€"])
        for button in buttons:
            with self.subTest(name=button["name"]):
                self.assertEqual(button["name"], button["title"])
                self.assertNotEqual(button["svg"], button["currency"])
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

    def test_the_card_links_read_issue_pr_pr_tour_then_the_status_chip(self):
        self.links_job()
        self.open_board()
        links = self.wait_for(LINKS, lambda l: len(l.get("098-links", [])) == 4, "the link row of 098-links")
        self.assertEqual(links["098-links"], [["A", "Issue #1", "https://example.invalid/issues/1"],
                                              ["A", "PR #12", "https://example.invalid/pull/12"],
                                              ["A", "PR Tour", "jobs/098-links/pr-tour/tour-12.html"],
                                              ["SPAN", "Mergeable", None]])
        tour = self.eval("JSON.stringify([...document.querySelectorAll('[data-job=\"098-links\"] .links a')]"
                         ".filter(a => a.textContent === 'PR Tour').map(a => [a.target, a.rel]))")
        self.assertEqual(tour, [["_blank", "noopener"]])

    def test_a_done_card_with_a_tour_file_links_it_and_a_card_without_one_does_not(self):
        self.open_board()
        links = self.wait_for(LINKS, lambda l: "010-merged" in l, "the board's cards")
        self.assertIn(["A", "PR Tour", "jobs/010-merged/pr-tour/tour-10.html"], links["010-merged"])
        for job_id, items in links.items():
            if job_id != "010-merged":
                with self.subTest(job=job_id):
                    self.assertNotIn("PR Tour", [text for _, text, _ in items])

    def test_a_narrow_card_with_all_four_link_items_wraps_without_sideways_scroll(self):
        self.links_job(issue=123456789, pr=987654321)
        self.browse("set", "viewport", "360", "800")
        self.open_board()
        self.wait_for(LINKS, lambda l: len(l.get("098-links", [])) == 4, "the link row of 098-links")
        fit = ("JSON.stringify((() => { const c = document.querySelector('[data-job=\"098-links\"]');"
               " const l = c.querySelector('.links'); return {links: [l.scrollWidth, l.clientWidth],"
               " card: [c.scrollWidth, c.clientWidth], page: [document.documentElement.scrollWidth, innerWidth],"
               " tops: new Set([...l.children].map(e => Math.round(e.getBoundingClientRect().top))).size} })())")
        shown = self.eval(fit)
        self.assertLessEqual(shown["links"][0], shown["links"][1], shown)
        self.assertLessEqual(shown["card"][0], shown["card"][1], shown)
        self.assertLessEqual(shown["page"][0], shown["page"][1], shown)
        self.assertGreater(shown["tops"], 1, f"the row did not need to wrap: {shown}")

    def test_with_a_rate_euro_shows_first_a_click_shows_dollars_and_a_reload_keeps_them(self):
        self.set_rate()
        running = sum(j["live"] for j in board(self.repo / "factory" / "jobs")["jobs"])
        euro = f"{running} running · €{self.cost_sum() * RATE:.2f} API-equivalent · 1.2M tokens"
        dollars = f"{running} running · ${self.cost_sum():.2f} API-equivalent · 1.2M tokens"
        self.open_board()
        shown = self.wait_for(MONEY, lambda m: m["totals"] == euro, f"the totals line {euro!r}")
        self.assertEqual((shown["card"], shown["text"], shown["hidden"]), ("€4.00", "€", False))
        self.assertEqual((shown["name"], shown["title"]), ("Switch to dollars", "Switch to dollars"))
        self.open_drawer("010-merged", "Fixture job merged")
        self.assertIn(" · €4.00 · ", self.eval(MONEY)["drawer"])
        self.browse("press", "Escape")
        # The closing drawer covers the header until it has slid away.
        self.wait_for(SLIDING, lambda moving: not moving, "the drawer to close")

        self.browse("click", "#currency-toggle")
        shown = self.wait_for(MONEY, lambda m: m["totals"] == dollars, f"the totals line {dollars!r}")
        self.assertEqual((shown["card"], shown["text"]), ("$5.00", "$"))
        self.assertEqual((shown["name"], shown["title"]), ("Switch to euro", "Switch to euro"))
        self.open_drawer("010-merged", "Fixture job merged")
        self.assertIn(" · $5.00 · ", self.eval(MONEY)["drawer"])

        self.browse("reload")
        shown = self.wait_for(MONEY, lambda m: m["totals"] == dollars, f"the totals line {dollars!r} after a reload")
        self.assertEqual((shown["card"], shown["text"], shown["name"]), ("$5.00", "$", "Switch to euro"))
        self.open_drawer("010-merged", "Fixture job merged")
        self.assertIn(" · $5.00 · ", self.eval(MONEY)["drawer"])

    def test_an_open_drawer_follows_a_click_on_the_toggle(self):
        self.set_rate()
        self.open_board()
        self.wait_for(MONEY, lambda m: m["card"] == "€4.00", "the euro cost of 010-merged")
        self.open_drawer("010-merged", "Fixture job merged")
        self.eval("(document.getElementById('currency-toggle').click(), JSON.stringify('clicked'))")
        shown = self.wait_for(MONEY, lambda m: " · $5.00 · " in m["drawer"], "the dollar cost in the drawer")
        self.assertEqual(shown["card"], "$5.00")

    def test_a_click_redraws_the_costs_at_once_without_waiting_for_a_poll(self):
        self.set_rate()
        self.open_board()
        self.wait_for(MONEY, lambda m: m["card"] == "€4.00", "the euro cost of 010-merged")
        # The click and the read run in one script, so no poll can redraw between them.
        shown = self.eval(f"(document.getElementById('currency-toggle').click(), {MONEY})")
        self.assertEqual((shown["card"], shown["text"]), ("$5.00", "$"))
        self.assertTrue(shown["totals"].startswith("8 running · $"), shown["totals"])

    def test_a_stored_value_that_is_not_eur_or_usd_shows_euro(self):
        self.set_rate()
        self.open_board()
        self.wait_for(MONEY, lambda m: m["card"] == "€4.00", "the euro cost of 010-merged")
        self.eval("(localStorage.setItem('factory-currency', 'gbp'), JSON.stringify('stored'))")
        self.browse("reload")
        shown = self.wait_for(MONEY, lambda m: m["card"] == "€4.00", "the euro cost after a reload")
        self.assertEqual((shown["text"], shown["name"]), ("€", "Switch to dollars"))
        self.assertIn("€", shown["totals"])

    def test_with_storage_blocked_euro_shows_and_a_click_shows_dollars(self):
        self.set_rate()
        script = self.repo / "block-storage.js"
        script.write_text(BLOCK_STORAGE)
        self.open_board(None, "--init-script", str(script))
        shown = self.wait_for(MONEY, lambda m: m["card"] == "€4.00", "the euro cost of 010-merged")
        self.assertEqual((shown["text"], shown["name"]), ("€", "Switch to dollars"))
        self.browse("click", "#currency-toggle")
        shown = self.wait_for(MONEY, lambda m: m["card"] == "$5.00", "the dollar cost of 010-merged")
        self.assertEqual((shown["text"], shown["name"]), ("$", "Switch to euro"))
        self.assertTrue(shown["totals"].startswith("8 running · $"), shown["totals"])
        self.assertEqual("", self.browse("errors").strip())

    def test_without_a_rate_costs_show_in_dollars_and_the_toggle_is_hidden_whatever_is_stored(self):
        dollars = f"8 running · ${self.cost_sum():.2f} API-equivalent · 1.2M tokens"
        self.open_board()
        self.wait_for(MONEY, lambda m: m["totals"] == dollars, f"the totals line {dollars!r}")
        self.eval("(localStorage.setItem('factory-currency', 'eur'), JSON.stringify('stored'))")
        self.browse("reload")
        shown = self.wait_for(MONEY, lambda m: m["totals"] == dollars, f"the totals line {dollars!r} after a reload")
        self.assertEqual((shown["card"], shown["hidden"], shown["shown"]), ("$5.00", True, "none"))
        self.open_drawer("010-merged", "Fixture job merged")
        self.assertIn(" · $5.00 · ", self.eval(MONEY)["drawer"])

    def test_the_fixture_board_shows_a_working_gate_chip_and_a_working_reviewer_chip(self):
        self.open_board()
        chips = self.wait_for(WORKING, lambda c: "012-gate" in c and "006-review" in c, "the fixture cards")
        self.assertEqual([c[:2] for c in chips["012-gate"]], [["gate", True]])
        self.assertEqual([c[:2] for c in chips["006-review"]], [["gate", False], ["code", False], ["spec", False],
                                                                 ["adv", True]])
        gates = ("JSON.stringify([...document.querySelectorAll('.chip.gate.stage-run')]"
                 ".map(ch => ch.closest('[data-job]').dataset.job))")
        self.assertEqual(self.eval(gates), ["012-gate"])

    def test_a_working_gate_or_reviewer_chip_pulses_and_a_pending_one_does_not(self):
        self.write_job("098-review", stage="review", round=1, agents={"reviewers": {"code": "m", "spec": "m"}},
                       reviews={"code": "pending", "spec": "pending"})
        (self.job_dir("098-review") / "round-1").mkdir()
        (self.job_dir("098-review") / "round-1" / "checks.md").write_text("GATE: PASS\n")
        (self.job_dir("098-review") / "round-1" / "review-spec.md").write_text("VERDICT: PASS\n")
        self.write_job("099-gate", stage="gate", round=1)
        self.write_job("099-idle", stage="build", round=1)
        ids = ("098-review", "099-gate", "099-idle")
        self.open_board()
        chips = self.wait_for(WORKING, lambda c: all(j in c for j in ids), "the working chip cards")
        self.assertEqual(chips["098-review"], [["gate", False, "none"], ["code", True, "pulse"],
                                               ["spec", False, "none"]])
        self.assertEqual(chips["099-gate"], [["gate", True, "pulse"]])
        self.assertEqual(chips["099-idle"], [["gate", False, "none"]])
        title = "JSON.stringify(document.querySelectorAll('[data-job=\"098-review\"] .round .chip')[1].title)"
        self.assertEqual(self.eval(title), "code: pending")

        self.browse("set", "media", "reduced-motion")
        self.browse("reload")
        chips = self.wait_for(WORKING, lambda c: all(j in c for j in ids), "the working chip cards under reduced motion")
        self.assertEqual(chips["098-review"][1], ["code", True, "none"])
        self.assertEqual(chips["099-gate"], [["gate", True, "none"]])
