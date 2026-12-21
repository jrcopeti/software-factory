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

    def test_totals_count_the_live_jobs_and_sum_their_cost(self):
        jobs = board(self.repo / "factory" / "jobs")["jobs"]
        running = sum(j["live"] for j in jobs)
        self.assertEqual(running, 7)  # the six live fixture jobs and 096-blocked
        expected = f"{running} running · ${sum(j['cost'] for j in jobs):.2f} API-equivalent"
        self.open_board()
        self.wait_for(TOTALS, lambda t: t == expected, f"the totals line {expected!r}")
