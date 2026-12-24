"""Open the real dashboard in a browser over the fixture jobs and fail on any error the page shows.

The dashboard catches its own errors and writes them into the drawer or the status bar, so the test
checks those too, not only the uncaught page errors.
"""

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from tests.git_env import clean_env
from tests.harness import SOURCE, Env

FIXTURES = SOURCE / "tests" / "fixtures" / "dashboard-jobs"
URL_RE = re.compile(r"^http://127\.0\.0\.1:\d+/dashboard\.html$")
MISSING = ("agent-browser is not on PATH. Install it with `npm install -g agent-browser`, "
           "then run `agent-browser install`.")
# What a user sees: the drawer's file buttons, its error note and the status bar.
DRAWER = ("JSON.stringify({num: document.getElementById('d-num').textContent,"
          " files: document.querySelectorAll('#d-files button.file').length,"
          " note: [...document.querySelectorAll('#d-doc .note')].map(n => n.textContent).join(' '),"
          " status: document.getElementById('status').className,"
          " statusText: document.getElementById('status').textContent})")
CARDS = "JSON.stringify([...document.querySelectorAll('[data-job]')].map(c => c.dataset.job))"
ROUTED = {"code": "m", "spec": "m", "adversarial": "m"}


def round_chips(job_id):
    """The chips of each round row (R1, R2, ...) on a job's card: each chip's label and verdict class, gate first."""
    return ("JSON.stringify([...document.querySelectorAll('[data-job=\"%s\"] .round')]"
            ".map(row => [row.querySelector('.r').textContent,"
            " [...row.querySelectorAll('.chip')].map(c => [c.textContent,"
            " ['PASS', 'CHANGES', 'FAIL', 'stage-run', 'bad'].find(k => c.classList.contains(k)) || ''])])"
            ".filter(([r]) => /^R\\d+$/.test(r)))" % job_id)


class DashboardBrowserTest(Env):
    def setUp(self):
        super().setUp()
        self.session = self.tmp.name
        self.addCleanup(self.close_session)
        shutil.copy2(SOURCE / "factory" / "dashboard.html", self.repo / "factory" / "dashboard.html")
        shutil.copytree(SOURCE / "factory" / "dashboard", self.repo / "factory" / "dashboard")
        shutil.copytree(FIXTURES, self.repo / "factory" / "jobs")
        for path in FIXTURES.glob("*/job.json"):
            pr = json.loads(path.read_text())["pr"]
            if pr:
                self.fixtures["prs"][str(pr)] = {"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": False}
        self.save_fixtures()

    def close_session(self):
        if shutil.which("agent-browser"):
            subprocess.run(["agent-browser", "--session", self.session, "close"],
                           capture_output=True, text=True, timeout=60)

    def serve(self):
        proc = subprocess.Popen([sys.executable, str(self.repo / "factory" / "bin" / "dashboard"), str(self.repo)],
                                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        url = proc.stdout.readline().strip()
        self.assertRegex(url, URL_RE)
        return url

    def browse(self, *args):
        """Run one agent-browser command in this run's session and return its stdout."""
        res = subprocess.run(["agent-browser", "--session", self.session, *args],
                             env=clean_env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, f"agent-browser {' '.join(args)} failed: {res.stdout}{res.stderr}")
        return res.stdout

    def click(self, selector):
        """Click once the element can be reached: a closing drawer covers the cards for a moment, longer on a busy machine."""
        deadline = time.time() + 20
        while True:
            res = subprocess.run(["agent-browser", "--session", self.session, "click", selector],
                                 env=clean_env(), capture_output=True, text=True, timeout=60)
            if res.returncode == 0:
                return
            out = res.stdout + res.stderr  # "is not visible" while the drawer slides, "is covered by" while it is open
            if not ("not visible" in out or "cover" in out) or time.time() > deadline:
                self.fail(f"agent-browser click {selector} failed: {res.stdout}{res.stderr}")
            time.sleep(0.2)

    def page(self, js):
        """The value of a JS expression that returns a JSON string."""
        return json.loads(json.loads(self.browse("eval", js)))

    def wait_for(self, js, done, what):
        """Poll the page until done(value) is true. Fail with the last value, which holds what the page showed."""
        deadline = time.time() + 20
        while True:
            value = self.page(js)
            if done(value):
                return value
            if time.time() > deadline:
                self.fail(f"timed out waiting for {what}: {value}")
            time.sleep(0.2)

    def test_every_card_opens_without_an_error(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        ids = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())
        url = self.serve()
        self.browse("open", url)
        self.wait_for(CARDS, lambda cards: sorted(cards) == ids, "a card for every fixture job")

        for job_id in ids:
            md_files = sum(1 for _ in (FIXTURES / job_id).rglob("*.md"))
            self.click(f'[data-job="{job_id}"] .feature')  # the card's middle can be a link, which opens no drawer
            shown = self.wait_for(DRAWER, lambda d: d["num"].startswith(job_id) and (d["files"] == md_files or d["note"]),
                                  f"the drawer of {job_id}")
            self.assertEqual(shown["note"], "", f"{job_id}: the drawer shows an error: {shown['note']}")
            self.assertNotIn("error", shown["status"].split(), f"{job_id}: the status bar shows an error: {shown['statusText']}")
            self.assertEqual(shown["files"], md_files, f"{job_id}: the drawer lists {shown['files']} files, not {md_files}")
            self.browse("press", "Escape")

        errors = [line for line in self.browse("errors").splitlines() if line.startswith("✗") and "404" not in line]
        self.assertEqual(errors, [], "uncaught page errors:\n" + "\n".join(errors))

    def write_job(self, job_id, stage, round_, reviews, files, pr=None):
        """Write a job into the temp jobs folder with the given round files."""
        folder = self.repo / "factory" / "jobs" / job_id
        folder.mkdir(parents=True, exist_ok=True)
        job = {"id": job_id, "issue": 90, "title": f"Job {job_id}", "issue_url": None, "pr": pr, "pr_url": None,
               "branch": f"fix/issue-90-{job_id}", "worktree": f".worktrees/{job_id}", "stage": stage,
               "round": round_, "round_limit": 3, "intake": None, "agents": {"reviewers": ROUTED},
               "gate": None, "reviews": reviews, "cost_usd": 1.0, "started": "2026-01-01T00:00:00Z", "ended": None}
        (folder / "job.json").write_text(json.dumps(job))
        for name, text in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text + "\n")

    def test_a_later_round_draws_only_its_picked_reviewers(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        files = {"round-1/checks.md": "GATE: PASS", "round-1/review-code.md": "VERDICT: CHANGES",
                 "round-1/review-spec.md": "VERDICT: PASS", "round-1/review-adversarial.md": "VERDICT: PASS",
                 "round-2/checks.md": "GATE: PASS"}
        self.write_job("090-picked", "review", 2, {"spec": "pending"}, files)
        self.browse("open", self.serve())
        js = round_chips("090-picked")
        rows = self.wait_for(js, lambda rows: len(rows) == 2, "both round rows of 090-picked")
        self.assertEqual(rows[0], ["R1", [["gate", "PASS"], ["code", "CHANGES"], ["spec", "PASS"], ["adv", "PASS"]]])
        self.assertEqual(rows[1], ["R2", [["gate", "PASS"], ["spec", "stage-run"]]])

        (self.repo / "factory" / "jobs" / "090-picked" / "round-2" / "review-spec.md").write_text("VERDICT: PASS\n")
        rows = self.wait_for(js, lambda rows: rows[1][1][-1][1] == "PASS", "round 2's spec verdict")
        self.assertEqual(rows[1], ["R2", [["gate", "PASS"], ["spec", "PASS"]]])

        self.write_job("090-picked", "build", 3, {}, {})
        rows = self.wait_for(js, lambda rows: len(rows) == 3, "round 3's row of 090-picked")
        self.assertEqual(rows[1], ["R2", [["gate", "PASS"], ["spec", "PASS"]]])

    def test_a_missing_review_keeps_the_round_waiting(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        files = {"round-1/checks.md": "GATE: PASS", "round-1/review-code.md": "VERDICT: PASS",
                 "round-1/review-spec.md": "VERDICT: CHANGES"}
        self.write_job("091-missing", "review", 1, {r: "pending" for r in ROUTED}, files)
        self.browse("open", self.serve())
        rows = self.wait_for(round_chips("091-missing"), lambda rows: len(rows) == 1, "the round row of 091-missing")
        self.assertEqual(rows[0], ["R1", [["gate", "PASS"], ["code", "PASS"], ["spec", "CHANGES"], ["adv", "stage-run"]]])

    def test_the_drawer_links_the_pr_tour_only_when_it_exists(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.write_job("092-tour", "review", 1, {}, {"issue.md": "# Tour", "pr-tour/tour-7.html": "<p>tour</p>"}, pr=7)
        self.write_job("093-no-tour", "review", 1, {}, {"issue.md": "# No tour", "spec.md": "# Spec"}, pr=8)
        self.browse("open", self.serve())
        self.wait_for(CARDS, lambda cards: "093-no-tour" in cards, "the cards of the tour jobs")
        tour = ("JSON.stringify([...document.querySelectorAll('#d-links a')]"
                ".filter(a => a.textContent === 'PR Tour').map(a => a.getAttribute('href')))")

        self.click('[data-job="092-tour"]')
        self.wait_for(DRAWER, lambda d: d["num"].startswith("092-tour") and d["files"] == 1, "the drawer of 092-tour")
        hrefs = self.wait_for(tour, lambda hrefs: hrefs, "the PR tour link of 092-tour")
        self.assertEqual(hrefs, ["jobs/092-tour/pr-tour/tour-7.html"])
        self.browse("press", "Escape")

        self.click('[data-job="093-no-tour"]')
        shown = self.wait_for(DRAWER, lambda d: d["num"].startswith("093-no-tour") and d["files"] == 2,
                              "the drawer of 093-no-tour")
        self.assertEqual(self.page(tour), [])
        self.assertEqual(shown["note"], "")
        self.assertNotIn("error", shown["status"].split())

    def test_the_card_and_the_drawer_show_the_same_pr_status_chip(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.fixtures["prs"]["8"] = {"state": "OPEN", "mergeable": "CONFLICTING", "isDraft": False}
        self.save_fixtures()
        self.browse("open", self.serve())
        card = ("JSON.stringify({chips: [...document.querySelectorAll('[data-job=\"008-approved\"] .links .pr-status')]"
                ".map(c => [c.textContent, c.className]),"
                " flag: document.querySelector('[data-job=\"008-approved\"] .card-top .flag').outerHTML,"
                " hint: document.querySelector('[data-job=\"008-approved\"] .hint').textContent})")
        shown = self.wait_for(card, lambda c: c["chips"], "the PR status chip on 008-approved")
        self.assertEqual(shown["chips"], [["Conflict", "chip pr-status bad"]])
        self.assertEqual(shown["flag"], '<span class="flag approved">MERGE IT</span>')
        self.assertIn("Review PR #8 on GitHub", shown["hint"])
        mergeable = card.replace("008-approved", "009-needs-human")
        self.assertEqual(self.wait_for(mergeable, lambda c: c["chips"], "the PR status chip on 009-needs-human")["chips"],
                         [["Mergeable", "chip pr-status PASS"]])

        self.click('[data-job="008-approved"]')
        drawer = "JSON.stringify([...document.querySelectorAll('#d-links .pr-status')].map(c => c.textContent))"
        self.wait_for(DRAWER, lambda d: d["num"].startswith("008-approved"), "the drawer of 008-approved")
        self.assertEqual(self.wait_for(drawer, lambda chips: chips, "the PR status chip in the drawer"), ["Conflict"])

    def test_a_merged_pr_chip_takes_the_merged_tone_and_an_open_one_the_plain_look(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.fixtures["prs"]["8"] = {"state": "OPEN", "mergeable": "UNKNOWN", "isDraft": False}
        self.fixtures["prs"]["9"] = {"state": "MERGED", "mergeable": "UNKNOWN", "isDraft": False}
        self.save_fixtures()
        self.browse("open", self.serve())
        # Each chip's text, class and colour, and the colours of --merged and --muted read the same way.
        chips = ("JSON.stringify((() => { const tone = (v) => { const p = document.createElement('span');"
                 " p.style.color = `var(${v})`; document.body.append(p); const c = getComputedStyle(p).color; p.remove();"
                 " return c }; const chip = (sel) => { const c = document.querySelector(sel);"
                 " return c && [c.textContent, c.className, getComputedStyle(c).color] };"
                 " return {merged: chip('[data-job=\"009-needs-human\"] .links .pr-status'),"
                 " open: chip('[data-job=\"008-approved\"] .links .pr-status'),"
                 " drawer: chip('#d-links .pr-status'), tones: [tone('--merged'), tone('--muted')]} })())")
        shown = self.wait_for(chips, lambda c: c["merged"] and c["open"], "the PR status chips")
        merged, muted = shown["tones"]
        self.assertNotEqual(merged, muted)
        self.assertEqual(shown["merged"], ["Merged", "chip pr-status merged", merged])
        self.assertEqual(shown["open"], ["Open", "chip pr-status", muted])
        self.click('[data-job="009-needs-human"]')
        drawer = self.wait_for(chips, lambda c: c["drawer"], "the PR status chip in the drawer")["drawer"]
        self.assertEqual(drawer, ["Merged", "chip pr-status merged", merged])

    def test_a_capitalised_id_shows_a_card_and_opens_its_drawer(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        job_id = "012-PRW-23-one-decision-file"
        self.write_job(job_id, "build", 1, {}, {"issue.md": "# Step", "spec.md": "# Spec"})
        self.browse("open", self.serve())
        self.wait_for(CARDS, lambda cards: job_id in cards, f"the card of {job_id}")
        num = "JSON.stringify(document.querySelector('[data-job=\"%s\"] .num').textContent)" % job_id
        self.assertEqual(self.page(num), "012 · PRW-23-one-decision-file")

        self.click(f'[data-job="{job_id}"]')
        shown = self.wait_for(DRAWER, lambda d: d["num"].startswith(job_id) and d["files"] == 2, f"the drawer of {job_id}")
        self.assertEqual(shown["note"], "")
        self.assertNotIn("error", shown["status"].split())

    def test_an_open_drawer_picks_up_a_new_file_on_the_next_poll(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.write_job("094-poll", "build", 1, {}, {"issue.md": "# Poll"})
        self.browse("open", self.serve())
        self.wait_for(CARDS, lambda cards: "094-poll" in cards, "the card of 094-poll")
        self.click('[data-job="094-poll"]')
        self.wait_for(DRAWER, lambda d: d["num"].startswith("094-poll") and d["files"] == 1, "the drawer of 094-poll")

        (self.repo / "factory" / "jobs" / "094-poll" / "spec.md").write_text("# Spec\n")
        shown = self.wait_for(DRAWER, lambda d: d["files"] == 2 or "error" in d["status"].split(),
                              "the new file in the open drawer")
        self.assertNotIn("error", shown["status"].split(), f"the status bar shows an error: {shown['statusText']}")
        self.assertEqual(shown["files"], 2)

    def test_a_job_that_fails_to_load_shows_its_error_in_the_status_bar(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        folder = self.repo / "factory" / "jobs" / "095-broken"
        folder.mkdir()
        (folder / "job.json").write_text("{")
        self.browse("open", self.serve())
        shown = self.wait_for(DRAWER, lambda d: "error" in d["status"].split() and "JSON" in d["statusText"],
                              "the JSON error in the status bar")
        self.assertNotIn("jobs/ ·", shown["statusText"])

    def test_the_page_applies_its_stylesheet(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.browse("open", self.serve())
        self.wait_for(CARDS, lambda cards: cards, "the fixture cards")
        style = ("JSON.stringify({bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(),"
                 " body: getComputedStyle(document.body).backgroundColor})")
        shown = self.page(style)
        self.assertNotEqual(shown["bg"], "", "the page has no --bg colour, so its stylesheet did not load")
        self.assertNotEqual(shown["body"], "rgba(0, 0, 0, 0)", "the page's background is not painted")

    def test_seven_reviewers_fit_one_line_at_the_minimum_column_width_in_both_themes(self):
        if not shutil.which("agent-browser"):
            self.fail(MISSING)
        self.browse("set", "viewport", "1280", "800")
        url = self.serve()
        # The row's rendered width, its chips' tops, and its max-content width from a hidden clone in the same card,
        # once the bundled font has loaded.
        fit = ("(() => { const row = [...document.querySelectorAll('[data-job=\"007-approve\"] .round')]"
               ".find(r => r.querySelector('.r').textContent === 'R1');"
               " const clone = row.cloneNode(true);"
               " clone.style.cssText = 'position: absolute; visibility: hidden; width: max-content';"
               " row.parentNode.appendChild(clone);"
               " const needed = clone.getBoundingClientRect().width; clone.remove();"
               " return JSON.stringify({theme: document.documentElement.dataset.theme,"
               " font: document.fonts.check('14px \"DM Sans\"'), width: row.getBoundingClientRect().width, needed,"
               " tops: [...row.querySelectorAll('.chip')].map(c => c.getBoundingClientRect().top)}); })()")
        for theme in ("dark", "light"):
            with self.subTest(theme=theme):
                self.browse("set", "media", theme)
                self.browse("open", url)
                rows = self.wait_for(round_chips("007-approve"), lambda rows: len(rows) == 1,
                                     "the round row of 007-approve")
                self.assertEqual(rows[0], ["R1", [["gate", "PASS"], ["code", "PASS"], ["spec", "PASS"], ["adv", "PASS"],
                                                  ["mut", "PASS"], ["sec", "PASS"], ["ux", "PASS"], ["ui", "PASS"]]])
                shown = self.wait_for(fit, lambda f: f["font"], "the bundled font")
                self.assertEqual(shown["theme"], theme)
                self.assertEqual(len(shown["tops"]), 8)
                self.assertEqual(len(set(shown["tops"])), 1, f"the chips wrap: {shown['tops']}")
                self.assertLessEqual(shown["needed"], shown["width"] - 16,
                                     f"the row needs {shown['needed']}px of its {shown['width']}px, less than 16px spare")

        self.click('[data-job="007-approve"]')
        md_files = sum(1 for _ in (FIXTURES / "007-approve").rglob("*.md"))
        self.wait_for(DRAWER, lambda d: d["num"].startswith("007-approve") and d["files"] == md_files,
                      "the drawer of 007-approve")
        files = ("JSON.stringify([...document.querySelectorAll('#d-files button.file')].map(b => b.dataset.file)"
                 ".filter(f => f.startsWith('round-1/')))")
        self.assertEqual(self.page(files), ["round-1/checks.md", "round-1/review-code.md", "round-1/review-spec.md",
                                            "round-1/review-adversarial.md", "round-1/review-mutant.md",
                                            "round-1/review-security.md", "round-1/review-ux.md", "round-1/review-ui.md"])
