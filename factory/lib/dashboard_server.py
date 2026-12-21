"""The dashboard server: the HTTP handler, the port choice and the PR state cache.

It reads config.json itself, not through lib.config, so it starts on a broken one."""

import errno
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from lib.board import board, job_files

FACTORY = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
LOW, HIGH = 8000, 8999
PR_STATE_PATH = re.compile(r"/pr-state/([0-9]+)")
JOB_PATH = re.compile(r"/job/(.+)\.json")
TOUR_PAGE = re.compile(r"jobs/[^/]+/pr-tour/[^/]+\.html", re.IGNORECASE)
GH_TIMEOUT = 10
NO_STATE = {"state": None, "mergeable": None}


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


class PrStates:
    """Each PR's `gh pr view` answer, failures too, kept for `seconds`; one gh call per PR at a time."""

    def __init__(self, project, seconds):
        self.project, self.seconds = project, seconds
        self.cache = {}  # n -> (time, answer)
        self.locks = {}  # n -> Lock
        self.guard = threading.Lock()

    def fresh(self, n):
        hit = self.cache.get(n)
        if hit and time.monotonic() - hit[0] < self.seconds:
            return hit[1]

    def get(self, n):
        with self.guard:
            lock = self.locks.setdefault(n, threading.Lock())
        with lock:
            answer = self.fresh(n)
            if answer is None:
                answer = self.ask(n)
                self.cache[n] = (time.monotonic(), answer)
            return answer

    def ask(self, n):
        try:
            res = subprocess.run(["gh", "pr", "view", n, "--json", "state,mergeable"],
                                 capture_output=True, text=True, cwd=self.project, timeout=GH_TIMEOUT)
            if res.returncode != 0:
                return NO_STATE
            data = json.loads(res.stdout)
            return {"state": data["state"], "mergeable": data["mergeable"]}
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            return NO_STATE


class Handler(SimpleHTTPRequestHandler):
    """Static files, plus the read-only GET /board.json, GET /job/<id>.json and GET /pr-state/<n>."""

    states = None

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
            return self.send_json(board(Path(self.directory) / "jobs"))
        if path.startswith("/job/"):
            m = JOB_PATH.fullmatch(path)
            files = m and job_files(Path(self.directory) / "jobs", unquote(m.group(1)))
            return self.send_json(files) if files else self.send_error(404)
        if not path.startswith("/pr-state"):
            return super().do_GET()
        m = PR_STATE_PATH.fullmatch(path)
        if not m:
            return self.send_error(404)
        self.send_json(self.states.get(m.group(1)))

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


def bind(start, directory, states=None):
    """Bind the first free port from `start`, wrapping inside the range; no probe first."""
    handler = partial(Handler, directory=str(directory))
    Handler.states = states
    size = HIGH - LOW + 1
    for i in range(size):
        port = LOW + (start - LOW + i) % size
        try:
            return ThreadingHTTPServer((HOST, port), handler)
        except OSError as err:
            if err.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
    die(f"no free port in {LOW}-{HIGH}")
