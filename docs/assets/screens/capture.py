#!/usr/bin/env python3
"""Render the README's screenshots from twelve of the owner's own jobs.

Run from the repo root: python3 docs/assets/screens/capture.py --jobs <the owner's factory/jobs>
Needs agent-browser, exiftool and Python 3.10+. It copies and scrubs the jobs into a temp folder, sets eight of them
back to an earlier move there, and serves the dashboard from that copy. It never writes a job file into the repo. It
prints one line per card: the job id and the elapsed time it shows.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
# The one instant every shot is taken at, after every cut.
CLOCK = "2026-12-24T16:00:00Z"
WIDTH = 1440
# The board's jobs, each with the (stage, round) of the advance line it is set back to, or None to keep it whole.
BOARD = {
    "163-IMP-3-the-recheck-agent": ("needs-info", 0),
    "173-PBP-5-root-readme-rewrite": ("spec", 0),
    "168-DSB-14a-card-links-one": ("build", 3),
    "171-PBP-3-agents-and-skills": ("gate", 3),
    "162-IMP-2-warn-when-the": ("review", 5),
    "160-DSB-13-light-mode": ("approve", 2),
    "170-PBP-2-dashboard-guide": ("needs-human", 2),
    "172-PBP-3a-guide-names-every": ("approved", 2),
    "159-DSB-11-archive-and-unarchive": None,
    "161-DSB-14-the-redesign": None,
    "155-MUT-7a-remove-a-reviewer": None,
    "114-PRW-18-smoke-runs": None,
}
# The drawer's job, and the close-up card: the same job set back to its approval, waiting for the owner's merge. The
# close-up keeps every report: the merge re-ran round 3's checks after the cut, which rewrote its checks.md.
DRAWER_JOB = "159-DSB-11-archive-and-unarchive"
CLOSE_UP_JOB = "159-DSB-11-archive-and-unarchive"
CLOSE_UP_CUT = ("approved", 3)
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
CLOSE_UP_CHIP = "Mergeable"
# The numbered callouts of each shot, in order: what each points at, its CSS selector, and the side of it the
# number sits on (left, right or below).
CALLOUTS = {
    "dashboard-callouts": [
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
HOME = re.compile(r"/(?:Users|home)/[^/\s\"']+")
# A spec's Brain context section: its heading through the line before the next ## heading.
BRAIN_CONTEXT = re.compile(r"^## Brain context.*?(?=^## |\Z)", re.M | re.S)
# The fields that hold a later moment than a cut, and that the board reads none of.
LATER = ("merged_by", "archived", "kept", "prose", "brief_add", "round_head", "last_picked")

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


def reports(source):
    """The job's .md reports, top level and in its round-<n>/ folders, as paths relative to source. digest.md is
    left out: it holds the brain's private text."""
    found = [*source.glob("*.md"), *(p for d in source.glob("round-*") if d.is_dir() for p in d.glob("*.md"))]
    return sorted(p.relative_to(source).as_posix() for p in found if p.name != "digest.md")


def scrubbed(value):
    """A parsed JSON value with every home path in its strings turned to ~. Scrubbing the JSON text instead would
    eat the backslash of an escape that follows a path."""
    if isinstance(value, str):
        return HOME.sub("~", value)
    if isinstance(value, list):
        return [scrubbed(v) for v in value]
    if isinstance(value, dict):
        return {scrubbed(k): scrubbed(v) for k, v in value.items()}
    return value


def copy_job(source, dest, cut, every_report=False):
    """Copy the job in source to dest, scrubbed, and set back to the advance line with cut's (stage, round) when cut
    is given, keeping only the reports last written at or before it unless every_report. The copy keeps job.json's
    brain field, for the card's brain line."""
    events = read_events(source)
    kept = reports(source)
    if cut:
        line = next(e for e in events if e.get("kind") == "advance" and (e["to"], e["round"]) == cut)
        events = events[:events.index(line) + 1]
        at = ts(line["at"])
        if not every_report:
            kept = [r for r in kept if datetime.fromtimestamp((source / r).stat().st_mtime, timezone.utc) <= at]
    for rel in kept:
        text = HOME.sub("~", (source / rel).read_text())
        if rel == "spec.md":
            text = BRAIN_CONTEXT.sub("", text)
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (dest / rel).write_text(text)
    events = [{k: v for k, v in e.items() if not (e.get("kind") == "checks" and k == "key")} for e in events]
    (dest / "events.jsonl").write_text("".join(json.dumps(scrubbed(e)) + "\n" for e in events))
    job = json.loads((source / "job.json").read_text())
    del job["worktree"]
    if cut:
        set_back(job, events[-1], kept, dest)
    (dest / "job.json").write_text(json.dumps(scrubbed(job), indent=2) + "\n")


def set_back(job, line, kept, dest):
    """Give job the stage and round of its cut line, and drop or reset what it only had later."""
    job.update(stage=line["to"], round=line["round"], ended=None)
    for key in LATER:
        job.pop(key, None)
    if f"round-{job['round']}/checks.md" not in kept:
        job["gate"] = None
    if not any(r.startswith(f"round-{job['round']}/review-") for r in kept):
        job["reviews"] = {}
    if job["stage"] in ("intake", "needs-info", "spec"):  # no PR before build
        job.update(pr=None, pr_url=None)
        job.pop("owners", None)
    if job["stage"] == "needs-info":  # intake's answer, from the report that asked; no reviewer routed yet
        report = [r for r in kept if r.startswith("intake")][-1]
        head = dict(row.split(": ", 1) for row in (dest / report).read_text().splitlines()[:5])
        job["intake"] = {"decision": head["DECISION"], "rescoped": head["RESCOPED"] == "yes", "type": head["TYPE"],
                         "risk": head["RISK"], "surfaces": head["SURFACES"].split(", ")}
        job["agents"] = None


def build_root(tmp, jobs):
    """The temp root of factory/project.md's Dashboard fixtures recipe, with the board's jobs copied from jobs."""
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
    states = {}
    for job_id, cut in BOARD.items():
        job = put_job(jobs / job_id, factory / "jobs" / job_id, cut)
        if job_id in PR_CHIPS:
            states[str(job["pr"])] = PR_ANSWERS[PR_CHIPS[job_id]]
        if job_id == CLOSE_UP_JOB:
            states[str(job["pr"])] = PR_ANSWERS[CLOSE_UP_CHIP]
    (tmp / "pr-states.json").write_text(json.dumps(states))
    (tmp / "bin").mkdir()
    (tmp / "bin" / "gh").symlink_to(HERE / "fake_gh.py")
    (tmp / "clock.js").write_text(
        "(() => { const t = Date.parse('%s'), D = Date;"
        " globalThis.Date = class extends D { constructor(...a) { super(...(a.length ? a : [t])) }"
        " static now() { return t } } })()\n" % CLOCK)


def put_job(source, dest, cut, every_report=False):
    """Copy the job into the temp root as copy_job does, with its start shifted for the clock. Returns its job.json."""
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    copy_job(source, dest, cut, every_report)
    job = json.loads((dest / "job.json").read_text())
    job["started"] = shifted_started(job, read_events(dest), CLOCK)
    (dest / "job.json").write_text(json.dumps(job, indent=2))
    return job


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

    def board(self, url, chips):
        """Open the board in the dark theme and wait for every card and the PR chips in chips."""
        self.run("open", url)  # the theme is kept per origin, so set it on the page's own
        self.run("storage", "local", "set", "factory-theme", "dark")
        self.run("open", url)
        self.wait(CARDS, lambda cards: sorted(cards) == sorted(BOARD), "a card for every job")
        self.wait(CHIPS, lambda shown: all(shown.get(j) == c for j, c in chips.items()), "every PR chip")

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


@contextmanager
def serve(tmp, env):
    """Run the dashboard on the temp root and yield its URL, stopping it on the way out."""
    server = subprocess.Popen([sys.executable, str(tmp / "factory" / "bin" / "dashboard"), str(tmp)],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        url = server.stdout.readline().strip()
        if not url.startswith("http://127.0.0.1:"):
            raise SystemExit("the dashboard did not start")
        yield url
    finally:
        server.terminate()
        server.wait()
        server.stdout.close()


def capture(tmp, jobs, browser, env, out):
    """Draw the four shots into out."""
    browser.run("--init-script", str(tmp / "clock.js"), "open", "about:blank")
    browser.viewport(WIDTH, 900)
    with serve(tmp, env) as url:
        browser.board(url, PR_CHIPS)
        for job_id, text in sorted(browser.eval(ELAPSED)):
            print(job_id, text)
        browser.fit_board()
        browser.shot(out / "dashboard.png", "--full")
        browser.eval(callouts("dashboard-callouts"))
        browser.shot(out / "dashboard-callouts.png", "--full")
        browser.eval(UNDRAW)

        browser.viewport(WIDTH, 900)
        browser.eval(CLICK % f'[data-job="{DRAWER_JOB}"] .feature')
        browser.wait(DRAWER_READY, lambda d: d["open"] and d["on"], "the drawer")
        browser.eval(CLICK % '[data-file="decision-3.md"]')
        browser.wait(DRAWER_READY, lambda d: d["on"] == "decision-3.md" and d["doc"] and not d["moving"],
                     "decision-3.md in the drawer")
        browser.viewport(WIDTH, max(900, browser.eval(FILES_HEIGHT) + 40))
        browser.wait(DRAWER_READY, lambda d: not d["moving"], "the drawer to settle")
        browser.eval(callouts("drawer"))
        browser.shot(out / "drawer.png")

    # A new server, so the close-up job's PR is asked for from the start: the server asks only every 30s or more.
    browser.viewport(WIDTH, 900)
    put_job(jobs / CLOSE_UP_JOB, tmp / "factory" / "jobs" / CLOSE_UP_JOB, CLOSE_UP_CUT, every_report=True)
    with serve(tmp, env) as url:
        browser.board(url, {CLOSE_UP_JOB: CLOSE_UP_CHIP})
        height = browser.eval(CLOSE_UP % (CLOSE_UP_JOB, WIDTH))
        browser.viewport(WIDTH, height)
        browser.shot(out / "card.png")


SHOTS = ("dashboard", "dashboard-callouts", "drawer", "card")


def strip_metadata(out):
    for shot in SHOTS:
        subprocess.run(["exiftool", "-all=", "-tagsfromfile", "@", "-icc_profile", "-overwrite_original",
                        str(out / f"{shot}.png")], capture_output=True, check=True)


def main():
    parser = argparse.ArgumentParser(description="Render the README's screenshots.")
    parser.add_argument("--jobs", type=Path, required=True,
                        help="the owner's factory/jobs folder, which holds the board's twelve jobs")
    jobs = parser.parse_args().jobs
    missing = [job_id for job_id in BOARD if not (jobs / job_id / "job.json").is_file()]
    if missing:
        raise SystemExit(f"--jobs {jobs} lacks these jobs: {', '.join(missing)}")
    for tool in ("agent-browser", "exiftool"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is not on PATH")
    with tempfile.TemporaryDirectory(prefix="screens-") as name:
        tmp = Path(name)
        build_root(tmp, jobs)
        env = {**os.environ, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}",
               "SCREENS_PR_STATES": str(tmp / "pr-states.json"), "TZ": "UTC"}
        browser = Browser(env)
        out = tmp / "shots"
        out.mkdir()
        try:
            capture(tmp, jobs, browser, env, out)
        finally:
            subprocess.run(["agent-browser", "--session", browser.session, "close"], env=env,
                           capture_output=True, timeout=60)
        strip_metadata(out)
        # Only a run that drew every shot replaces the committed ones, so a failed run leaves them as they were.
        for shot in SHOTS:
            shutil.copy2(out / f"{shot}.png", HERE / f"{shot}.png")


if __name__ == "__main__":
    main()
