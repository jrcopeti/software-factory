#!/usr/bin/env python3
"""Render the README's screenshots from the demo jobs in jobs/ beside this file.

Run from the repo root: python3 docs/assets/screens/capture.py
Needs agent-browser, exiftool and Python 3.10+. It serves the dashboard from a temp copy of the demo
jobs, never from factory/jobs/, and prints one line per card: the job id and the elapsed time it shows.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
JOBS = HERE / "jobs"
# The one instant every shot is taken at, after every cut.
CLOCK = "2026-12-24T16:00:00Z"
WIDTH = 1440
# What `gh pr view` answers for each PR chip.
PR_ANSWERS = {
    "Draft": {"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": True},
    "Mergeable": {"state": "OPEN", "mergeable": "MERGEABLE", "isDraft": False},
}
PR_CHIPS = {
    "168-DSB-14a-card-links-one": "Draft",
    "171-PBP-3-agents-and-skills": "Draft",
    "162-IMP-2-warn-when-the": "Draft",
    "160-DSB-13-light-mode": "Draft",
    "170-PBP-2-dashboard-guide": "Mergeable",
    "172-PBP-3a-guide-names-every": "Mergeable",
}
# The numbered callouts of each shot, in order: what each points at, its CSS selector, and the side of it the
# number sits on (left, right or below).
CALLOUTS = {
    "board": [
        ("the Build column's header", "#board > section:nth-child(3) .col-head .count", "left"),
        ("the running card of 168", '[data-job="168-DSB-14a-card-links-one"] .card-top', "left"),
        ("the round chips on 162's card", '[data-job="162-IMP-2-warn-when-the"] .rounds', "left"),
        ("the MERGE IT flag on 172", '[data-job="172-PBP-3a-guide-names-every"] .flag', "below"),
        ("the Mergeable PR chip on 172", '[data-job="172-PBP-3a-guide-names-every"] .pr-status', "right"),
        ("the cost and tokens on 172", '[data-job="172-PBP-3a-guide-names-every"] .meta', "left"),
        ("the top bar's totals", "#totals", "left"),
        ("the Board / Archive switch", "nav.views", "right"),
    ],
    "drawer": [
        ("the file list", "#d-files", "left"),
        ("a tone marker", '#d-files [data-file="decision-3.md"] .v', "left"),
        ("the round groups", "#d-files div.group:nth-of-type(2)", "left"),
        ("the header's start and end times", "#d-times", "left"),
        ("the decision's first line", "#d-doc > :first-child", "left"),
    ],
}
SUMMARY_JOB = "159-DSB-11-archive-and-unarchive"
DRAWER_JOB = "159-DSB-11-archive-and-unarchive"
CLOSE_UP_JOB = "170-PBP-2-dashboard-guide"

# Draws a circled number beside each [number, selector, side] target, 18 screen pixels across at any page scale.
DRAW = """(() => {
  const size = 18 / devicePixelRatio
  for (const [n, sel, side] of %s) {
    const el = document.querySelector(sel)
    if (!el) throw new Error('no element for callout ' + n + ': ' + sel)
    const r = el.getBoundingClientRect()
    const gap = size / 6
    const x = side === 'left' ? r.left - size - gap
      : side === 'right' ? r.right + gap : r.left + r.width / 2 - size / 2
    const y = side === 'below' ? r.bottom + gap : r.top + r.height / 2 - size / 2
    const dot = document.createElement('div')
    dot.className = 'screens-callout'
    dot.textContent = n
    Object.assign(dot.style, {position: 'absolute', zIndex: 10000, boxSizing: 'border-box',
      width: size + 'px', height: size + 'px', left: Math.max(1, x + scrollX) + 'px',
      top: y + scrollY + 'px', borderRadius: '50%%', background: '#e8590c',
      color: '#fff', border: size / 11 + 'px solid #fff', textAlign: 'center',
      font: `700 ${size * 0.55}px/${size * 0.82}px system-ui, sans-serif`, boxShadow: '0 1px 3px rgba(0,0,0,.5)'})
    document.body.appendChild(dot)
  }
  return JSON.stringify('ok')
})()"""
UNDRAW = "document.querySelectorAll('.screens-callout').forEach((d) => d.remove()); JSON.stringify('ok')"
# Shows one card alone, three times its size, on the page's background.
CLOSE_UP = """(() => {
  const card = document.querySelector('[data-job="%s"]')
  const box = document.createElement('div')
  box.id = 'screens-close-up'
  Object.assign(box.style, {position: 'absolute', left: 0, top: 0, width: '%dpx', zIndex: 10000,
    background: getComputedStyle(document.body).backgroundColor, display: 'flex', justifyContent: 'center',
    padding: '48px 0', boxSizing: 'border-box'})
  const copy = card.cloneNode(true)
  Object.assign(copy.style, {width: card.offsetWidth + 'px', zoom: 3, margin: 0})
  box.appendChild(copy)
  document.body.appendChild(box)
  scrollTo(0, 0)
  return JSON.stringify(Math.ceil(box.getBoundingClientRect().height))
})()"""
# A click in the page itself, so a poll that redraws the drawer's file list can't swallow it.
CLICK = "document.querySelector('%s').click(); JSON.stringify('ok')"
# The board's full width, all seven columns at their least width, with its padding.
BOARD_WIDTH = "JSON.stringify(document.getElementById('board').scrollWidth)"
CARDS = "JSON.stringify([...document.querySelectorAll('[data-job]')].map((c) => c.dataset.job))"
CHIPS = ("JSON.stringify(Object.fromEntries([...document.querySelectorAll('[data-job]')]"
         ".map((c) => [c.dataset.job, c.querySelector('.pr-status')?.textContent || null])))")
ELAPSED = ("JSON.stringify([...document.querySelectorAll('[data-job]')].map((c) => [c.dataset.job,"
           " [...c.querySelectorAll('.meta span')].map((s) => s.textContent)"
           ".find((t) => /^(\\d+m|\\d+h\\d\\dm)$/.test(t))]))")
DRAWER_READY = ("JSON.stringify({open: document.body.classList.contains('open'),"
                " on: document.querySelector('#d-files .file.on')?.dataset.file || null,"
                " doc: document.querySelector('#d-doc > :first-child')?.textContent || '',"
                " moving: document.querySelector('.drawer').getAnimations().length})")
FILES_HEIGHT = ("JSON.stringify(Math.ceil(document.querySelector('.d-head').getBoundingClientRect().height"
                " + document.querySelector('#d-files').scrollHeight))")


def ts(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def shifted_started(job, events, clock):
    """The `started` that makes the card's elapsed time at `clock` equal the time from the job's real start to its
    last advance event; the real `started` for a job in merged or rejected."""
    if job["stage"] in ("merged", "rejected"):
        return job["started"]
    cut = [e for e in events if e.get("kind") == "advance"][-1]
    return (ts(clock) - (ts(cut["at"]) - ts(job["started"]))).isoformat().replace("+00:00", "Z")


def read_events(folder):
    return [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines() if line.strip()]


def build_root(tmp):
    """The temp root of factory/project.md's Dashboard fixtures recipe, with the demo jobs and run.html."""
    factory = tmp / "factory"
    (factory / "bin").mkdir(parents=True)
    shutil.copy2(REPO / "factory" / "dashboard.html", factory)
    shutil.copytree(REPO / "factory" / "dashboard", factory / "dashboard")
    shutil.copy2(REPO / "factory" / "bin" / "dashboard", factory / "bin")
    shutil.copy2(REPO / "factory" / "bin" / "job", factory / "bin")
    config = json.loads((REPO / "factory" / "config.json").read_text())
    template = json.loads((REPO / "templates" / "config.json").read_text())
    config.setdefault("dashboard", {})["eur_per_usd"] = template["dashboard"]["eur_per_usd"]
    (factory / "config.json").write_text(json.dumps(config, indent=2))
    shutil.copytree(REPO / "factory" / "lib", factory / "lib")
    shutil.copytree(JOBS, factory / "jobs")
    shutil.copy2(HERE / "run.html", factory)
    states = {}
    for folder in sorted((factory / "jobs").iterdir()):
        path = folder / "job.json"
        job = json.loads(path.read_text())
        job["started"] = shifted_started(job, read_events(folder), CLOCK)
        job["worktree"] = f".worktrees/{folder.name}"  # `job summary` refuses a job.json without one
        path.write_text(json.dumps(job, indent=2))
        if folder.name in PR_CHIPS:
            states[str(job["pr"])] = PR_ANSWERS[PR_CHIPS[folder.name]]
    (tmp / "pr-states.json").write_text(json.dumps(states))
    (tmp / "bin").mkdir()
    (tmp / "bin" / "gh").symlink_to(HERE / "fake_gh.py")
    (tmp / "claude").mkdir()  # an empty Claude config, so `job summary` reads no transcripts
    (tmp / "clock.js").write_text(
        "(() => { const t = Date.parse('%s'), D = Date;"
        " globalThis.Date = class extends D { constructor(...a) { super(...(a.length ? a : [t])) }"
        " static now() { return t } } })()\n" % CLOCK)


class Browser:
    """One agent-browser session of this run's own, named for its process, so two runs never share one."""

    def __init__(self, env):
        self.env = env
        self.session = f"screens-capture-{os.getpid()}"

    def run(self, *args):
        res = subprocess.run(["agent-browser", "--session", self.session, *args], env=self.env,
                             capture_output=True, text=True, timeout=120)
        if res.returncode != 0:
            raise SystemExit(f"agent-browser {' '.join(args[:2])} failed: {res.stdout}{res.stderr}")
        return res.stdout

    def eval(self, js):
        return json.loads(json.loads(self.run("eval", js)))

    def wait(self, js, done, what):
        deadline = time.time() + 30
        while True:
            value = self.eval(js)
            if done(value):
                return value
            if time.time() > deadline:
                raise SystemExit(f"timed out waiting for {what}: {value}")
            time.sleep(0.3)

    def board(self, url, theme, ids):
        """Open the board in the theme and wait for every card and PR chip."""
        self.run("storage", "local", "set", "factory-theme", theme)
        self.run("open", url)
        self.wait(CARDS, lambda cards: sorted(cards) == ids, "a card for every demo job")
        self.wait(CHIPS, lambda chips: all(chips.get(j) == c for j, c in PR_CHIPS.items()), "every PR chip")

    def viewport(self, width, height, scale=1):
        self.run("set", "viewport", str(width), str(height), str(scale))

    def fit_board(self):
        """Widen the page until all seven columns show, scaled so the shot stays WIDTH pixels wide."""
        need = self.eval(BOARD_WIDTH)
        self.viewport(need, 900, WIDTH / need)

    def shot(self, path, *flags):
        self.run("screenshot", *flags, str(path))


def callouts(name):
    return DRAW % json.dumps([[i + 1, sel, side] for i, (_, sel, side) in enumerate(CALLOUTS[name])])


def check_summary(env, tmp):
    """Fail unless run.html holds every line of `job summary` for the run's job."""
    res = subprocess.run([sys.executable, str(tmp / "factory" / "bin" / "job"), "summary", SUMMARY_JOB],
                         cwd=tmp, env=env, capture_output=True, text=True, check=True)
    page = (HERE / "run.html").read_text()
    missing = [line for line in res.stdout.splitlines() if line not in page]
    if missing:
        raise SystemExit("run.html lacks these lines of job summary:\n" + "\n".join(missing))


def capture(tmp, browser, env, out):
    """Draw the five shots into out."""
    ids = sorted(p.name for p in JOBS.iterdir() if p.is_dir())
    check_summary(env, tmp)
    server = subprocess.Popen([sys.executable, str(tmp / "factory" / "bin" / "dashboard"), str(tmp)],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        url = server.stdout.readline().strip()
        if not url.startswith("http://127.0.0.1:"):
            raise SystemExit("the dashboard did not start")
        browser.run("--init-script", str(tmp / "clock.js"), "open", "about:blank")
        browser.viewport(WIDTH, 900)
        browser.run("open", url)

        browser.board(url, "dark", ids)
        for job_id, text in sorted(browser.eval(ELAPSED)):
            print(job_id, text)
        browser.fit_board()
        browser.shot(out / "dashboard.png", "--full")
        browser.eval(callouts("board"))
        browser.shot(out / "board.png", "--full")
        browser.eval(UNDRAW)

        browser.viewport(WIDTH, 900)
        height = browser.eval(CLOSE_UP % (CLOSE_UP_JOB, WIDTH))
        browser.viewport(WIDTH, height)
        browser.shot(out / "needs-human.png")
        browser.viewport(WIDTH, 900)

        browser.board(url, "light", ids)
        browser.eval(CLICK % f'[data-job="{DRAWER_JOB}"] .feature')
        browser.wait(DRAWER_READY, lambda d: d["open"] and d["on"], "the drawer")
        browser.eval(CLICK % '[data-file="decision-3.md"]')
        browser.wait(DRAWER_READY, lambda d: d["on"] == "decision-3.md" and d["doc"] and not d["moving"],
                     "decision-3.md in the drawer")
        browser.viewport(WIDTH, max(900, browser.eval(FILES_HEIGHT) + 40))
        browser.wait(DRAWER_READY, lambda d: not d["moving"], "the drawer to settle")
        browser.eval(callouts("drawer"))
        browser.shot(out / "drawer.png")

        browser.viewport(WIDTH, 900)
        browser.run("open", url.replace("dashboard.html", "run.html"))
        browser.shot(out / "run.png", "--full")
    finally:
        server.terminate()
        server.wait()
        server.stdout.close()


SHOTS = ("board", "drawer", "needs-human", "dashboard", "run")


def strip_metadata(out):
    for name in SHOTS:
        subprocess.run(["exiftool", "-all=", "-tagsfromfile", "@", "-icc_profile", "-overwrite_original",
                        str(out / f"{name}.png")], capture_output=True, check=True)


def main():
    for tool in ("agent-browser", "exiftool"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is not on PATH")
    with tempfile.TemporaryDirectory(prefix="screens-") as name:
        tmp = Path(name)
        build_root(tmp)
        env = {**os.environ, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}",
               "SCREENS_PR_STATES": str(tmp / "pr-states.json"), "CLAUDE_CONFIG_DIR": str(tmp / "claude"),
               "TZ": "UTC"}
        browser = Browser(env)
        out = tmp / "shots"
        out.mkdir()
        try:
            capture(tmp, browser, env, out)
        finally:
            subprocess.run(["agent-browser", "--session", browser.session, "close"], env=env,
                           capture_output=True, timeout=60)
        strip_metadata(out)
        # Only a run that drew every shot replaces the committed ones, so a failed run leaves them as they were.
        for name in SHOTS:
            shutil.copy2(out / f"{name}.png", HERE / f"{name}.png")


if __name__ == "__main__":
    main()
