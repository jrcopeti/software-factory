"""Open the real dashboard over the fixture jobs and check what it draws from board.json: badge colours and totals."""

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
# Each card's meta spans as [text, title], keyed by job id.
META = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')].map(c => [c.dataset.job,"
        " [...c.querySelectorAll('.meta > span')].map(s => [s.textContent, s.title])])))")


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

    def wait_for(self, js, done, what):
        deadline = time.time() + 20
        while True:
            value = json.loads(json.loads(self.browse("eval", js)))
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
