"""The dashboard server: the HTTP handler, the port choice and the background PR status refresh.

It reads config.json itself, not through lib.config, so it starts on a broken one."""

import errno
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from lib.board import board, job_files, pr_numbers

FACTORY = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
LOW, HIGH = 8000, 8999
JOB_PATH = re.compile(r"/job/(.+)\.json")
TOUR_PAGE = re.compile(r"jobs/[^/]+/pr-tour/[^/]+\.html", re.IGNORECASE)
GH_TIMEOUT = 10


def die(msg):
    print(f"dashboard: {msg}", file=sys.stderr)
    sys.exit(1)


def main_worktree(start):
    """The main checkout of the repo `start` is in; `start` itself outside a git repo."""
    start = Path(start).resolve()
    res = subprocess.run(["git", "-C", str(start), "rev-parse", "--git-common-dir"],
                         capture_output=True, text=True)
    if res.returncode != 0:
        return FACTORY.parent if start == FACTORY else start
    common = (start / res.stdout.strip()).resolve()
    return common.parent if common.name == ".git" else common


def port_for(path):
    digest = hashlib.sha256(str(path).encode()).digest()
    return LOW + int.from_bytes(digest, "big") % (HIGH - LOW + 1)


def cache_seconds(config):
    """dashboard.pr_state_cache_seconds from a parsed config: 60 when unusable, else clamped to 30-300."""
    block = config.get("dashboard") if isinstance(config, dict) else None
    value = block.get("pr_state_cache_seconds") if isinstance(block, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 60
    return min(300, max(30, value))


def read_cache_seconds():
    try:
        return cache_seconds(json.loads((FACTORY / "config.json").read_text()))
    except (OSError, ValueError):
        return 60


class PrRefresh:
    """The last `gh pr view` answer per open PR, None when gh failed, refreshed by one daemon thread every `seconds`."""

    def __init__(self, project, jobs_dir, seconds):
        self.project, self.jobs_dir, self.seconds = project, jobs_dir, seconds
        self.answers = {}  # n -> answer or None
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self, timeout=GH_TIMEOUT + 1):
        """End the thread after its current pass, waiting up to `timeout`; True when it ended. Only tests call it."""
        self.stopped.set()
        if self.thread.ident is not None:
            self.thread.join(timeout)
        return not self.thread.is_alive()

    def snapshot(self):
        with self.lock:
            return dict(self.answers)

    def run(self):
        while not self.stopped.is_set():
            try:
                self.refresh()
            except Exception:  # one bad pass must not end the thread
                pass
            self.stopped.wait(self.seconds)

    def refresh(self):
        for n in pr_numbers(self.jobs_dir):
            answer = self.ask(n)
            with self.lock:
                self.answers[n] = answer

    def ask(self, n):
        try:
            res = subprocess.run(["gh", "pr", "view", str(n), "--json", "state,mergeable,isDraft"],
                                 capture_output=True, text=True, cwd=self.project, timeout=GH_TIMEOUT)
            if res.returncode != 0:
                return None
            return json.loads(res.stdout)
        except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
            return None


class Handler(SimpleHTTPRequestHandler):
    """Static files, plus the read-only GET /board.json and GET /job/<id>.json."""

    prs = None

    def end_headers(self):
        if self.is_tour_page():
            self.send_header("Content-Security-Policy", "sandbox allow-scripts")
        super().end_headers()

    def is_tour_page(self):
        """Decided on the file path translate_path resolves: no query, percent-decoded, any letter case."""
        path = getattr(self, "path", None)  # unset when the request line itself is bad
        if path is None:
            return False
        rel = os.path.relpath(self.translate_path(path), self.directory)
        return TOUR_PAGE.fullmatch(rel.replace(os.sep, "/")) is not None

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/board.json":
            return self.send_json(board(Path(self.directory) / "jobs", self.prs.snapshot()))
        if path.startswith("/job/"):
            m = JOB_PATH.fullmatch(path)
            files = m and job_files(Path(self.directory) / "jobs", unquote(m.group(1)), self.prs.snapshot())
            return self.send_json(files) if files else self.send_error(404)
        return super().do_GET()

    def do_HEAD(self):
        """HEAD /board.json gets GET's headers and no body; any other path is answered as before."""
        if self.path.split("?", 1)[0] == "/board.json":
            return self.do_GET()
        super().do_HEAD()

    def send_json(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def bind(start, directory, prs):
    """Bind the first free port from `start`, wrapping inside the range; no probe first."""
    handler = partial(Handler, directory=str(directory))
    Handler.prs = prs
    size = HIGH - LOW + 1
    for i in range(size):
        port = LOW + (start - LOW + i) % size
        try:
            return ThreadingHTTPServer((HOST, port), handler)
        except OSError as err:
            if err.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
    die(f"no free port in {LOW}-{HIGH}")
