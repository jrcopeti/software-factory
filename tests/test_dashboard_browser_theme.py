"""Open the real dashboard under a light or dark system setting and check the theme it shows: the background, the
toggle's name and icon, the logo, a click or Enter on the toggle, the stored choice after a reload, and the archive."""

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
VIEW = "JSON.stringify(document.getElementById('view-link').textContent)"
# What the user sees of the theme: the page background, the toggle's name and visible icon, and the logo's style.
THEME = ("JSON.stringify((() => { const t = document.getElementById('theme-toggle');"
         " const logo = getComputedStyle(document.querySelector('.logo')); return {"
         " bg: getComputedStyle(document.body).backgroundColor,"
         " name: t.getAttribute('aria-label'), title: t.title,"
         " icon: [...t.querySelectorAll('svg')].filter(s => getComputedStyle(s).display !== 'none')"
         ".map(s => s.getAttribute('class')),"
         " logo: [logo.filter, logo.mixBlendMode] } })())")
DARK_BG = "rgb(20, 20, 20)"
LIGHT_BG = "rgb(232, 230, 223)"
TO_LIGHT = "Switch to light theme"
TO_DARK = "Switch to dark theme"


class DashboardThemeBrowserTest(Env):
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

    def open_board(self, system):
        """Open the board with the system setting `system` and wait for its cards."""
        self.serve()
        self.browse("set", "media", system)
        self.browse("open", self.page)
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards")

    def reload(self):
        self.browse("reload")
        self.wait_for(CARDS, lambda c: "010-merged" in c, "the board's cards after a reload")

    def assertTheme(self, bg, name, icon):
        theme = self.eval(THEME)
        self.assertEqual((theme["bg"], theme["name"], theme["title"], theme["icon"]), (bg, name, name, [icon]), theme)

    def test_a_light_system_setting_with_no_choice_shows_light(self):
        self.open_board("light")
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")

    def test_a_dark_system_setting_shows_dark(self):
        self.open_board("dark")
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")

    def test_a_click_from_light_switches_to_dark_and_a_reload_keeps_it(self):
        self.open_board("light")
        self.browse("click", "#theme-toggle")
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")
        self.reload()
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")

    def test_enter_on_the_toggle_switches_to_light_and_the_choice_beats_a_dark_system_setting(self):
        self.open_board("dark")
        self.browse("focus", "#theme-toggle")
        self.browse("press", "Enter")
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")
        self.reload()
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")

    def test_the_logo_is_inverted_and_multiplied_in_light_and_lightened_in_dark(self):
        self.open_board("light")
        self.assertEqual(self.eval(THEME)["logo"], ["invert(1)", "multiply"])
        self.browse("click", "#theme-toggle")
        self.assertEqual(self.eval(THEME)["logo"], ["none", "lighten"])

    def test_the_archive_has_the_toggle_and_follows_the_stored_choice(self):
        self.open_board("light")
        self.browse("click", "#theme-toggle")
        self.browse("open", self.base + "/archived-jobs")
        self.wait_for(VIEW, lambda v: v == "Board", "the archive's header link")
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")
        self.browse("click", "#theme-toggle")
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")
