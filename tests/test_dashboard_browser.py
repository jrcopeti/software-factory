"""Open the real dashboard in a browser over the fixture jobs and fail on any error the page shows.

The dashboard catches its own errors and writes them into the drawer or the status bar, so the test
checks those too, not only the uncaught page errors.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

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


class DashboardBrowserTest(Env):
    def setUp(self):
        super().setUp()
        self.session = self.tmp.name
        self.addCleanup(self.close_session)
        shutil.copy2(SOURCE / "factory" / "dashboard.html", self.repo / "factory" / "dashboard.html")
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
                             env=os.environ, capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, f"agent-browser {' '.join(args)} failed: {res.stdout}{res.stderr}")
        return res.stdout

    def click(self, selector):
        """Click once the element can be reached: a closing drawer covers the cards for a moment, longer on a busy machine."""
        deadline = time.time() + 20
        while True:
            res = subprocess.run(["agent-browser", "--session", self.session, "click", selector],
                                 env=os.environ, capture_output=True, text=True, timeout=60)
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
            self.click(f'[data-job="{job_id}"]')
            shown = self.wait_for(DRAWER, lambda d: d["num"].startswith(job_id) and (d["files"] == md_files or d["note"]),
                                  f"the drawer of {job_id}")
            self.assertEqual(shown["note"], "", f"{job_id}: the drawer shows an error: {shown['note']}")
            self.assertNotIn("error", shown["status"].split(), f"{job_id}: the status bar shows an error: {shown['statusText']}")
            self.assertEqual(shown["files"], md_files, f"{job_id}: the drawer lists {shown['files']} files, not {md_files}")
            self.browse("press", "Escape")

        errors = [line for line in self.browse("errors").splitlines() if line.startswith("✗") and "404" not in line]
        self.assertEqual(errors, [], "uncaught page errors:\n" + "\n".join(errors))
