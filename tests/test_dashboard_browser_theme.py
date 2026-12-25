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
# The id of the view switch's link marked as the view on screen, or null before the first poll.
VIEW = "JSON.stringify(document.querySelector('.views a[aria-current=\"page\"]')?.id ?? null)"
# What the user sees of the theme: the page background, the toggle's name and visible icon, and the logo on show.
THEME = ("JSON.stringify((() => { const t = document.getElementById('theme-toggle');"
         " const logo = [...document.querySelectorAll('.logo')].filter(i => getComputedStyle(i).display !== 'none').map(i => i.className); return {"
         " bg: getComputedStyle(document.body).backgroundColor,"
         " name: t.getAttribute('aria-label'), title: t.title,"
         " icon: [...t.querySelectorAll('svg')].filter(s => getComputedStyle(s).display !== 'none')"
         ".map(s => s.getAttribute('class')),"
         " logo } })())")
SCRIM = "JSON.stringify(getComputedStyle(document.querySelector('.scrim')).backgroundColor)"
# The toggle's focus ring, read while it has keyboard focus.
RING = ("JSON.stringify((() => { const t = document.getElementById('theme-toggle'); const s = getComputedStyle(t);"
        " return {visible: t.matches(':focus-visible'), outline: [s.outlineStyle, s.outlineWidth, s.outlineColor],"
        " offset: s.outlineOffset} })())")
# Makes every use of localStorage throw, as blocked storage does.
BLOCK_STORAGE = ("Object.defineProperty(window, 'localStorage',"
                 " {get() { throw new DOMException('blocked', 'SecurityError') }})\n")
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

    def open_board(self, system, *launch):
        """Open the board with the system setting `system` and wait for its cards; `launch` are browser flags."""
        self.serve()
        self.browse(*launch, "set", "media", system)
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

    def test_the_logo_is_black_in_light_and_white_in_dark(self):
        self.open_board("light")
        self.assertEqual(self.eval(THEME)["logo"], ["logo logo-light"])
        self.browse("click", "#theme-toggle")
        self.assertEqual(self.eval(THEME)["logo"], ["logo logo-dark"])

    def test_the_archive_has_the_toggle_and_follows_the_stored_choice(self):
        self.open_board("light")
        self.browse("click", "#theme-toggle")
        self.browse("open", self.base + "/archived-jobs")
        self.wait_for(VIEW, lambda v: v == "view-archive", "the switch to mark the archive")
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")
        self.browse("click", "#theme-toggle")
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")

    def test_a_stored_value_that_is_not_light_or_dark_is_ignored(self):
        self.open_board("light")
        self.eval("(localStorage.setItem('factory-theme', 'blue'), JSON.stringify('stored'))")
        self.reload()
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")

    def test_blocked_storage_follows_the_system_and_the_toggle_still_switches(self):
        script = self.repo / "block-storage.js"
        script.write_text(BLOCK_STORAGE)
        self.open_board("light", "--init-script", str(script))
        self.assertTheme(LIGHT_BG, TO_DARK, "sun")
        self.browse("click", "#theme-toggle")
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")
        self.assertEqual("", self.browse("errors").strip())

    def test_back_to_the_board_shows_the_choice_stored_on_the_archive(self):
        self.open_board("light")
        self.browse("click", "#view-archive")
        self.wait_for(VIEW, lambda v: v == "view-archive", "the switch to mark the archive")
        self.browse("click", "#theme-toggle")
        self.browse("back")
        self.wait_for(VIEW, lambda v: v == "view-board", "the switch to mark the board")
        self.assertTheme(DARK_BG, TO_LIGHT, "moon")

    def test_the_scrim_takes_each_theme_s_scrim_colour(self):
        self.open_board("dark")
        self.assertEqual("rgba(0, 0, 0, 0.6)", self.eval(SCRIM))
        self.browse("click", "#theme-toggle")
        self.assertEqual("rgba(22, 21, 15, 0.35)", self.eval(SCRIM))

    def test_keyboard_focus_on_the_toggle_shows_the_active_ring(self):
        self.open_board("dark")
        self.browse("focus", "#theme-toggle")
        ring = self.eval(RING)
        self.assertEqual(ring, {"visible": True, "outline": ["solid", "2px", "rgb(116, 180, 255)"], "offset": "2px"})
