"""The dashboard server: the HTTP handler, the port choice and the background PR status refresh.

It reads config.json itself, not through lib.config, so it starts on a broken one."""

import errno
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote

from lib.board import board, job_files, job_folder, pr_numbers, read_job
from lib.jsonfile import BadJson, read_json

FACTORY = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
LOW, HIGH = 8000, 8999
JOB_PATH = re.compile(r"/job/(.+)\.json")
GH_TIMEOUT = 10
WRITE_PATH = re.compile(r"/(archive|unarchive)/([^/]+)")
# Ids `job` reads as an issue number, a step name or an option, not as a job id.
NOT_A_JOB_ID = re.compile(r"[0-9]+|[A-Za-z]{3}-[0-9]+[A-Za-z]*|-.*", re.ASCII | re.DOTALL)
JOB_TIMEOUT = 30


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


def read_config():
    """The parsed config.json, or None when it can't be read or parsed."""
    try:
        return read_json(FACTORY / "config.json")
    except (OSError, BadJson):
        return None


def cache_seconds(config):
    """dashboard.pr_state_cache_seconds from a parsed config: 60 when unusable, else clamped to 30-300."""
    block = config.get("dashboard") if isinstance(config, dict) else None
    value = block.get("pr_state_cache_seconds") if isinstance(block, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 60
    return min(300, max(30, value))


def read_cache_seconds():
    return cache_seconds(read_config())


def eur_per_usd(config):
    """dashboard.eur_per_usd from a parsed config when it is a finite number above 0, else None."""
    block = config.get("dashboard") if isinstance(config, dict) else None
    value = block.get("eur_per_usd") if isinstance(block, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        usable = math.isfinite(value) and value > 0
    except OverflowError:  # a whole number too big for a float
        return None
    return value if usable else None


def read_eur_per_usd():
    return eur_per_usd(read_config())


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
    """Static files, the page at / and /archived-jobs, the read-only GET /board.json and /job/<id>.json, and POST
    /archive/<id> and /unarchive/<id>, which run `job` and are refused without this server's own Origin."""

    prs = None

    def end_headers(self):
        if self.in_jobs():
            self.send_header("Content-Security-Policy", "sandbox allow-scripts")
        super().end_headers()

    def in_jobs(self):
        """Whether the path is jobs/ or below it, decided on the file path translate_path resolves: no query,
        percent-decoded, `..` resolved. casefold, as a case-insensitive disk also opens jobs spelled with a long s."""
        path = getattr(self, "path", None)  # unset when the request line itself is bad
        if path is None:
            return False
        rel = os.path.relpath(self.translate_path(path), self.directory)
        return rel.split(os.sep)[0].casefold() == "jobs"

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/board.json":
            view = parse_qs(query, keep_blank_values=True).get("view")
            if view not in (None, ["archive"]):
                return self.send_error(400, "view must be archive")
            data = board(Path(self.directory) / "jobs", self.prs.snapshot(), archive=view is not None)
            return self.send_json({**data, "eur_per_usd": read_eur_per_usd()})
        if path in ("/", "/archived-jobs"):
            self.path = "/dashboard.html"
        if path.startswith("/job/"):
            m = JOB_PATH.fullmatch(path)
            files = m and job_files(Path(self.directory) / "jobs", unquote(m.group(1)), self.prs.snapshot())
            return self.send_json(files) if files else self.send_error(404)
        return super().do_GET()

    def do_HEAD(self):
        """HEAD /board.json gets GET's headers and no body, / and /archived-jobs are the page's; any other path is
        answered as before."""
        path = self.path.split("?", 1)[0]
        if path == "/board.json":
            return self.do_GET()
        if path in ("/", "/archived-jobs"):
            self.path = "/dashboard.html"
        super().do_HEAD()

    def do_POST(self):
        """Archive or unarchive one job through `job`, run as a subprocess. Any Origin but this server's own is
        refused before anything else, and the id must be a job folder's name. The body is ignored."""
        if self.headers.get_all("Origin") != [f"http://{HOST}:{self.server.server_address[1]}"]:
            return self.send_json({"error": "the Origin is not this dashboard's"}, 403)
        m = WRITE_PATH.fullmatch(self.path)
        job_id = m and unquote(m.group(2))
        folder = job_id and not NOT_A_JOB_ID.fullmatch(job_id) and job_folder(Path(self.directory) / "jobs", job_id)
        if not folder:
            return self.send_json({"error": "not found"}, 404)
        try:
            res = subprocess.run([sys.executable, str(Path(self.directory) / "bin" / "job"), m.group(1), folder.name],
                                 capture_output=True, text=True, cwd=Path(self.directory).parent, timeout=JOB_TIMEOUT)
        except subprocess.TimeoutExpired:
            return self.send_json({"error": f"job {m.group(1)} took more than {JOB_TIMEOUT} seconds"}, 500)
        except OSError as err:
            return self.send_json({"error": f"job could not run: {err.strerror or err}"}, 500)
        if res.returncode == 1 and res.stderr.startswith("job: "):
            return self.send_json({"error": res.stderr[len("job: "):].strip()}, 409)
        if res.returncode != 0:
            return self.send_json({"error": f"job {m.group(1)} failed with exit code {res.returncode}"}, 500)
        job = read_job(folder)[0]
        if job is None:
            return self.send_json({"error": "job.json can't be read after the change"}, 500)
        return self.send_json({"id": folder.name, "archived": job.get("archived"), "kept": job.get("kept") is True})

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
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


def bind_exact(port, directory, prs):
    """Bind `port` and no other; exits 1 when it is taken. No probe first."""
    Handler.prs = prs
    try:
        return ThreadingHTTPServer((HOST, port), partial(Handler, directory=str(directory)))
    except OSError as err:
        if err.errno not in (errno.EADDRINUSE, errno.EACCES):
            raise
    die(f"port {port} is taken")
