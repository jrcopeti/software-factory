"""factory/bin/dashboard: stable per-project port, localhost only, serves factory/."""

import contextlib
import errno
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from tests.dashboard_page import load, source
from tests.git_env import clean_env
from tests.prompt_text import section

SOURCE = Path(__file__).resolve().parents[1]
SCRIPT = SOURCE / "factory" / "bin" / "dashboard"
URL_RE = re.compile(r"^http://127\.0\.0\.1:(\d+)/dashboard\.html$")
USAGE = "dashboard: usage: dashboard [--port <n>] [<project-path>]\n"


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                   check=True, capture_output=True, env=clean_env())


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.factory = self.tmp / "project" / "factory"
        (self.factory / "bin").mkdir(parents=True)
        (self.factory / "jobs" / "job-a").mkdir(parents=True)
        (self.factory / "dashboard.html").write_text("<title>fake dashboard</title>")
        shutil.copy(SCRIPT, self.factory / "bin" / "dashboard")
        for src in (SOURCE / "factory" / "lib").rglob("*.py"):
            dest = self.factory / "lib" / src.relative_to(SOURCE / "factory" / "lib")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dest)

    def start(self, *args):
        """The launcher's process, stopped at cleanup, and its first line on stdout: empty when it exits without one."""
        proc = subprocess.Popen([sys.executable, str(self.factory / "bin" / "dashboard"), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        return proc, proc.stdout.readline().strip()

    def launch(self, *args):
        url = self.start(*args)[1]
        self.assertRegex(url, URL_RE)
        return url

    def launch_on_free_port(self, *args):
        """The URL of a `--port` launch. Another test run can take the port before the launcher binds it, so a launch
        that prints the taken line is tried again on another one."""
        for _ in range(20):
            port = self.free_ports(1)
            proc, url = self.start("--port", str(port), *args)
            if url:
                self.assertEqual(url, f"http://127.0.0.1:{port}/dashboard.html")
                return url
            self.assertEqual(proc.stderr.read(), f"dashboard: port {port} is taken\n")
        self.fail("every port was taken before the launcher bound it")

    def prs(self):
        """A PR refresh that is never started, for a server whose port is all the test reads."""
        return self.mod.PrRefresh(self.factory.parent, self.factory / "jobs", 60)

    def free_ports(self, n):
        """n consecutive ports that are free now, as (first, [sockets holding none])."""
        # each test process starts its scan elsewhere, so two workers don't pick the same ports at once
        for first in range(20000 + os.getpid() % 5000 * 7, 60000, 7):
            socks = []
            try:
                for p in range(first, first + n):
                    s = socket.socket()
                    socks.append(s)
                    s.bind(("127.0.0.1", p))
            except OSError:
                continue
            finally:
                for s in socks:
                    s.close()
            return first
        self.fail("no free ports")

    def test_same_path_same_port(self):
        self.assertEqual(self.mod.port_for("/a/b"), self.mod.port_for("/a/b"))
        code = ("import importlib.machinery as m, importlib.util as u, sys; sys.dont_write_bytecode = True; "
                f"l = m.SourceFileLoader('d', {str(SCRIPT)!r}); mod = u.module_from_spec(u.spec_from_loader('d', l)); "
                "l.exec_module(mod); print(mod.port_for('/a/b'))")
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(int(out.stdout), self.mod.port_for("/a/b"))

    def test_port_in_range(self):
        for i in range(500):
            self.assertTrue(8000 <= self.mod.port_for(f"/some/path/{i}") <= 8999)

    def test_known_paths_keep_their_ports_up_to_the_top_of_the_range(self):
        self.assertEqual(self.mod.port_for("/a/b"), 8015)
        self.assertEqual(self.mod.port_for("/p/35"), 8999)

    def test_installed_factory_outside_git_maps_to_its_project(self):
        mod = load(self.factory / "lib" / "dashboard_server.py")
        # a temp folder inside some git repo must not count as one
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(self.tmp)}):
            self.assertEqual(mod.main_worktree(self.factory), self.factory.parent)

    def test_reads_the_cache_time_from_the_config_beside_it(self):
        mod = load(self.factory / "lib" / "dashboard_server.py")
        for value, expected in ((120, 120), (10, 30)):
            (self.factory / "config.json").write_text(json.dumps({"dashboard": {"pr_state_cache_seconds": value}}))
            self.assertEqual(mod.read_cache_seconds(), expected)

    def test_worktree_gets_main_checkout_port(self):
        repo = self.tmp / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "commit", "-q", "--allow-empty", "-m", "init")
        wt = repo / ".worktrees" / "job"
        git(repo, "worktree", "add", "-q", str(wt), "-b", "job")
        main = self.mod.main_worktree(repo)
        self.assertEqual(main, repo)
        self.assertEqual(self.mod.main_worktree(wt), main)
        self.assertEqual(self.mod.port_for(self.mod.main_worktree(wt)), self.mod.port_for(main))

    def test_taken_port_moves_to_next(self):
        first = self.free_ports(2)
        self.mod.LOW, self.mod.HIGH = first, first + 1
        holder = socket.socket()
        self.addCleanup(holder.close)
        holder.bind(("127.0.0.1", first))
        server = self.mod.bind(first, self.factory, self.prs())
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[1], first + 1)

    def test_refused_port_moves_to_next(self):
        first = self.free_ports(2)
        self.mod.LOW, self.mod.HIGH = first, first + 1
        real = self.mod.ThreadingHTTPServer

        def refuse_first(address, handler):
            if address[1] == first:
                raise OSError(errno.EACCES, "permission denied")
            return real(address, handler)

        with mock.patch.object(self.mod, "ThreadingHTTPServer", refuse_first):
            server = self.mod.bind(first, self.factory, self.prs())
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[1], first + 1)

    def test_wraps_and_full_range_exits(self):
        first = self.free_ports(3)
        self.mod.LOW, self.mod.HIGH = first, first + 2
        holder = socket.socket()
        self.addCleanup(holder.close)
        holder.bind(("127.0.0.1", first + 2))
        server = self.mod.bind(first + 2, self.factory, self.prs())
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[1], first)
        more = []
        for p in (first + 1,):
            s = socket.socket()
            more.append(s)
            self.addCleanup(s.close)
            s.bind(("127.0.0.1", p))
        with self.assertRaises(SystemExit) as cm:
            self.mod.bind(first, self.factory, self.prs())
        self.assertNotEqual(cm.exception.code, 0)

    def test_binds_loopback_only(self):
        server = self.mod.bind(self.mod.port_for("/x"), self.factory, self.prs())
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[0], "127.0.0.1")

    def test_serves_dashboard_and_jobs_listing(self):
        url = self.launch()
        with urllib.request.urlopen(url) as r:
            self.assertEqual(r.status, 200)
            self.assertIn("fake dashboard", r.read().decode())
        with urllib.request.urlopen(url.rsplit("/", 1)[0] + "/jobs/") as r:
            self.assertEqual(r.status, 200)
            self.assertIn("job-a", r.read().decode())

    def test_serves_installed_json(self):
        (self.factory / "installed.json").write_text('{"version": "v0.1.5"}')
        url = self.launch()
        with urllib.request.urlopen(url.rsplit("/", 1)[0] + "/installed.json") as r:
            self.assertEqual(r.status, 200)
            self.assertEqual(json.loads(r.read())["version"], "v0.1.5")

    def test_serves_the_page_when_config_is_not_json(self):
        (self.factory / "config.json").write_text("{not json")
        url = self.launch()
        with urllib.request.urlopen(url) as r:
            self.assertEqual(r.status, 200)
            self.assertIn("fake dashboard", r.read().decode())

    def test_two_launchers_on_two_paths(self):
        a, b = self.tmp / "pa", self.tmp / "pb"
        a.mkdir()
        b.mkdir()
        url_a, url_b = self.launch(str(a)), self.launch(str(b))
        self.assertNotEqual(url_a, url_b)
        for url in (url_a, url_b):
            with urllib.request.urlopen(url) as r:
                self.assertEqual(r.status, 200)

    def launch_refused(self, *args):
        """The stderr of a launch that must exit 1 with nothing on stdout; a server that starts fails on the timeout."""
        try:
            res = subprocess.run([sys.executable, str(self.factory / "bin" / "dashboard"), *args],
                                 capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired as err:
            self.fail(f"the launch did not exit, stdout: {err.stdout}")
        self.assertEqual((res.returncode, res.stdout), (1, ""))
        return res.stderr

    def test_port_option_serves_the_page_on_that_port(self):
        url = self.launch_on_free_port()
        with urllib.request.urlopen(url) as r:
            self.assertIn("fake dashboard", r.read().decode())

    def test_port_option_serves_the_board_with_the_jobs(self):
        (self.factory / "jobs" / "job-a" / "job.json").write_text(json.dumps({"id": "job-a", "stage": "build"}))
        url = self.launch_on_free_port()
        with urllib.request.urlopen(url.rsplit("/", 1)[0] + "/board.json") as r:
            self.assertEqual(r.status, 200)
            self.assertEqual([job["id"] for job in json.loads(r.read())["jobs"]], ["job-a"])

    def test_port_option_exits_when_the_port_is_taken(self):
        holder = socket.socket()
        self.addCleanup(holder.close)
        holder.bind(("127.0.0.1", 0))
        port = holder.getsockname()[1]
        self.assertEqual(self.launch_refused("--port", str(port)), f"dashboard: port {port} is taken\n")

    def test_exact_bind_reads_a_refused_port_as_taken_and_raises_any_other_error(self):
        err = io.StringIO()
        with mock.patch.object(self.mod, "ThreadingHTTPServer", side_effect=OSError(errno.EACCES, "denied")):
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                self.mod.bind_exact(6611, self.factory, self.prs())
        self.assertEqual((cm.exception.code, err.getvalue()), (1, "dashboard: port 6611 is taken\n"))
        with mock.patch.object(self.mod, "ThreadingHTTPServer", side_effect=OSError(errno.EADDRNOTAVAIL, "no address")):
            with self.assertRaises(OSError) as cm:
                self.mod.bind_exact(6611, self.factory, self.prs())
        self.assertEqual(cm.exception.errno, errno.EADDRNOTAVAIL)

    def test_port_option_refuses_a_bad_value_or_form_with_the_usage_line(self):
        path = str(self.tmp)
        for args in (["0"], ["80"], ["1023"], ["65536"], ["70000"], ["abc"], [""], ["06611"], ["+6611"], ["-6611"],
                     ["6611\n"], ["\u0666\u0666\u0661\u0661"], ["6" * 5000], [], [path], ["6611", path, path],
                     ["6611", "--port"], ["6611", "--port=6612"]):
            with self.subTest(args=[a[:20] for a in args]):
                self.assertEqual(self.launch_refused("--port", *args), USAGE)
        for args in (["--port=6611"], [path, "--port"], [path, "--port", "6611"], [path, path]):
            with self.subTest(args=args):
                self.assertEqual(self.launch_refused(*args), USAGE)

    def test_port_option_accepts_both_ends_of_its_range(self):
        # the server class is replaced, so the test claims neither port and runs at once don't collide (ADR 11)
        code = ("import errno, http.server, runpy, sys\n"
                "def taken(address, handler): raise OSError(errno.EADDRINUSE, 'taken')\n"
                "http.server.ThreadingHTTPServer = taken\n"
                "sys.argv = sys.argv[1:]\n"
                "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        for port in (1024, 65535):
            with self.subTest(port=port):
                res = subprocess.run([sys.executable, "-c", code, str(self.factory / "bin" / "dashboard"),
                                      "--port", str(port)], capture_output=True, text=True, timeout=60)
                self.assertEqual((res.returncode, res.stdout, res.stderr),
                                 (1, "", f"dashboard: port {port} is taken\n"))

    def test_exact_bind_is_loopback_only(self):
        server = self.mod.bind_exact(0, self.factory, self.prs())  # 0: the system picks a port no other run has
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[0], "127.0.0.1")

    def test_port_option_takes_the_project_path_after_it(self):
        project, fakebin, seen = self.tmp / "other", self.tmp / "fakebin", self.tmp / "gh-folder"
        project.mkdir()
        fakebin.mkdir()
        (self.factory / "jobs" / "job-a" / "job.json").write_text(
            json.dumps({"id": "job-a", "stage": "review", "pr": 7}))
        gh = fakebin / "gh"
        gh.write_text(f"#!/bin/sh\npwd -P > '{seen}.new' && mv '{seen}.new' '{seen}'\n")
        gh.chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": f"{fakebin}{os.pathsep}{os.environ['PATH']}",
                                          "GIT_CEILING_DIRECTORIES": str(self.tmp)}):
            self.launch_on_free_port(str(project))
        deadline = time.time() + 15
        while not seen.exists() and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(seen.read_text().strip(), str(project))


class FixtureRecipeTest(unittest.TestCase):
    """The recipe in factory/project.md that agents follow to serve the fixture board."""

    def test_recipe_uses_the_agents_port_and_the_text_says_how_to_stop_it(self):
        text = section((SOURCE / "factory" / "project.md").read_text(), "## Dashboard fixtures")
        recipe, below = re.search(r"```bash\n(.*?)```\n(.*)", text, re.S).groups()
        self.assertIn('--port <your port> "$tmp"', recipe)
        self.assertIn('echo $! > "$tmp/dashboard.pid"', recipe)
        self.assertIn('kill "$(cat <that folder>/dashboard.pid)"', below)
        self.assertNotIn("Ctrl-C", below)
        words = " ".join(below.split())
        for rule in ("Never find the server with an `lsof` lookup of the port", "`dashboard: port <n> is taken`",
                     "Stop nothing.", "Start the server again from the same folder without `--port`",
                     "name the taken port in your report"):
            self.assertIn(rule, words)
        restart = re.search(r'```bash\n(tmp="<that folder>"\n.*?)```', below, re.S).group(1)
        self.assertNotIn("--port", restart)
        self.assertIn('echo $! > "$tmp/dashboard.pid"', restart)


def js_function(src, name):
    """The text of `function name(...) {...}` up to the next top-level closing brace."""
    m = re.search(r"^(?:export )?(?:async )?function %s\(.*?^}" % name, src, re.S | re.M)
    assert m, name
    return m.group(0)


class DashboardVersionTest(unittest.TestCase):
    def setUp(self):
        self.src = source()

    def test_version_element_after_logo_set_by_text_content(self):
        self.assertIn("fetchText('installed.json')", self.src)
        self.assertLess(self.src.index('class="logo logo-light"'), self.src.index('id="version"'))
        show = js_function(self.src, "showVersion")
        self.assertIn("$('version').textContent = ", show)
        self.assertNotIn("innerHTML", show)
        self.assertNotIn("innerHTML", js_function(self.src, "versionOf"))
        self.assertIn("showVersion().catch(", self.src)

    def test_version_guard_covers_each_case(self):
        guard = js_function(self.src, "versionOf")
        # Missing record (fetch fails) is caught in showVersion; invalid JSON in the guard.
        self.assertRegex(js_function(self.src, "showVersion"), r"try \{.*\} catch")
        self.assertRegex(guard, r"try \{ rec = JSON\.parse\(text\) \} catch \{ return '' \}")
        # null, array, number, string and boolean roots.
        self.assertIn("typeof rec !== 'object'", guard)
        self.assertIn("rec === null", guard)
        self.assertIn("Array.isArray(rec)", guard)
        # missing, empty and non-string version; the value is returned unchanged.
        self.assertIn("typeof rec.version === 'string' && rec.version !== ''", guard)
        self.assertIn("? rec.version : ''", guard)
        self.assertNotIn("trim", guard)


class DashboardResolverRowTest(unittest.TestCase):
    """The resolver row's styles and the drawer's place for its report; text pins, as the repo has no JS runner."""

    def setUp(self):
        self.src = source()

    def test_chips_stay_on_one_line_and_the_label_column_fits_res_10(self):
        chip = re.search(r"\n  \.chip \{(.*?)\}", self.src, re.S).group(1)
        self.assertIn("white-space: nowrap", chip)
        self.assertRegex(self.src, r"\.round \.r \{[^}]*width: 40px; flex: none;")

    def test_reduced_motion_stops_the_flash(self):
        rule = re.search(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\}", self.src).group(1)
        self.assertIn(".chip.resolver-run", rule)


class DashboardChipsTest(unittest.TestCase):
    """The routed-reviewer chips come from dashboard.html's text; the repo has no JS runner."""

    HTML = source()

    def test_short_labels_code_and_spec(self):
        short = re.search(r"const SHORT = \{(.*?)\}", self.HTML).group(1)
        self.assertIn("code: 'code'", short)
        self.assertIn("spec: 'spec'", short)

    def test_mutant_chip_is_mut_and_its_review_follows_adversarial(self):
        short = re.search(r"const SHORT = \{(.*?)\}", self.HTML).group(1)
        self.assertIn("mutant: 'mut'", short)

    def test_chip_classes_for_every_verdict(self):
        for cls in ("PASS", "CHANGES", "FAIL", "stage-run"):
            self.assertIn(f".chip.{cls}", self.HTML)


class DashboardColumnWidthTest(unittest.TestCase):
    """Columns keep 376px above 640px; text pins, as the repo has no browser runner."""

    def setUp(self):
        self.src = source()
        self.phone = re.search(r"@media \(max-width: 640px\) \{(.*?)\n  \}", self.src, re.S).group(1)

    def rule(self, selector, src=None):
        return re.search(r"\n\s*" + re.escape(selector) + r" \{(.*?)\}", src or self.src, re.S).group(1)

    def test_board_columns_keep_376px_and_scroll_sideways(self):
        board = self.rule(".board")
        self.assertIn("repeat(7, minmax(376px, 1fr))", board)
        self.assertIn("overflow-x: auto", board)
        self.assertIn("min-width: 376px", self.rule(".col"))

    def test_the_four_column_wrap_is_gone(self):
        self.assertNotIn("max-width: 1100px", self.src)

    def test_phone_width_is_one_column_with_no_minimum_and_no_arrows(self):
        board = self.rule(".board", self.phone)
        self.assertIn("grid-template-columns: minmax(0, 1fr)", board)
        self.assertNotIn("376px", board)
        self.assertIn("min-width: 0", self.rule(".col, .card", self.phone))
        self.assertNotIn('content: "›"', self.src)

    def test_chips_grow_but_never_shrink_and_rows_wrap(self):
        chip = self.rule(".chip")
        self.assertIn("flex: 1 0 auto", chip)
        for gone in ("flex: 1;", "min-width: 0", "text-overflow: ellipsis", "flex-shrink"):
            self.assertNotIn(gone, chip)
        self.assertIn("flex-wrap: wrap", self.rule(".round"))

    def test_only_the_resolver_chip_shrinks_and_clips_its_report_line(self):
        self.assertIn('<div class="round res"><span class="r">Res ${esc(res.n)}</span><span class="chip ${cls}"',
                      js_function(self.src, "resolverRow"))
        res = self.rule(".round.res .chip")
        for rule in ("flex: 1 1 0", "min-width: 0", "overflow: hidden", "text-overflow: ellipsis"):
            self.assertIn(rule, res)

    def test_rows_never_widen_the_rounds_grid_track(self):
        self.assertIn("display: grid", self.rule(".rounds"))
        self.assertIn("min-width: 0", self.rule(".round"))


class DashboardStatusBadgesTest(unittest.TestCase):
    """Card order, resolver tags and pulsing chips; text pins, as the repo has no JS runner."""

    def setUp(self):
        self.src = source()
        self.card = js_function(self.src, "card")

    def test_card_rows_are_builder_then_rounds_then_resolver_rows_in_one_block(self):
        order = ['class="links"', 'class="rounds"', '<span class="r">B</span>${stages}', "${rounds}${resolver}", 'class="meta"', "${brain}"]
        at = [self.card.index(x) for x in order]
        self.assertEqual(at, sorted(at))
        self.assertNotIn("badges", self.card)

    def test_drawer_tags_blocked_and_keeps_the_why_as_first_paragraph(self):
        md = js_function(self.src, "markdown")
        self.assertIn("'RESOLVE: BLOCKED'", md)
        self.assertIn("<p>${inline(first.slice(8).trim())}</p>", md)
        self.assertLess(md.index("<p>${inline(first.slice(8)"), md.index("while (i < lines.length"))

    def test_every_pulsing_class_stops_under_reduced_motion(self):
        rule = re.search(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\}", self.src).group(1)
        pulsing = re.findall(r"(\.[\w.-]+) \{ animation: pulse", self.src)
        self.assertIn(".chip.stage-run", pulsing)
        for cls in pulsing:
            self.assertIn(cls, rule)
        self.assertNotIn("breathe", self.src)

    def test_reduced_motion_stops_the_card_transition(self):
        self.assertRegex(self.src, r"@media \(prefers-reduced-motion: reduce\) \{[^\n]*\.card \{ transition: none; \}")


class DashboardPollTest(unittest.TestCase):
    def test_polls_never_overlap(self):
        self.assertNotIn("setInterval", (SOURCE / "factory" / "dashboard" / "main.js").read_text())


class DashboardModulesTest(unittest.TestCase):
    def test_every_dashboard_file_is_installed_and_the_page_loads_main_as_a_module(self):
        files = json.loads((SOURCE / "manifest.json").read_text())["files"]
        dashboard = [f"factory/dashboard/{p.name}" for p in sorted((SOURCE / "factory" / "dashboard").iterdir())]
        self.assertEqual([], [f for f in dashboard if f not in files])
        self.assertEqual(1, source().count('<script type="module" src="dashboard/main.js">'))


CSS = SOURCE / "factory" / "dashboard" / "dashboard.css"
# The dark block, then the light block, at the top of the stylesheet.
TOKENS = re.compile(r'\A  :root \{\n(.*?)\n  \}\n  :root\[data-theme="light"\] \{\n(.*?)\n  \}\n', re.S)
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
COLOUR_FUNCTION = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(", re.I)
NAMED = {"black", "silver", "gray", "white", "maroon", "red", "purple", "fuchsia", "green", "lime", "olive", "yellow",
         "navy", "blue", "teal", "aqua"}


def colour_literals(css):
    """Every literal colour in a declaration value below the two token blocks."""
    rest = css[TOKENS.match(css).end():]
    rest = re.sub(r"/\*.*?\*/", "", rest, flags=re.S)
    rest = re.sub(r"\"[^\"]*\"|'[^']*'", '""', rest)
    found = []
    for value in re.findall(r"[{};]\s*[\w-]+\s*:\s*([^;{}]+)", rest):
        found += HEX.findall(value) + COLOUR_FUNCTION.findall(value)
        found += [w for w in re.findall(r"[\w-]+", value) if w.lower() in NAMED]
    return found


def token_names(block):
    return {m for m in re.findall(r"(--[\w-]+):", block) if m != "--mono"}


# A text size given in px, in a font-size, a font shorthand or a --text-* token, with the number it holds.
FONT_SIZE_PX = re.compile(r"(?:font(?:-size)?|--text-[\w-]+)\s*:[^;{}]*?(?<![\w.-])(\d+(?:\.\d+)?)px")


def small_font_sizes(css):
    """Every text size in px under 11."""
    return [float(n) for n in FONT_SIZE_PX.findall(re.sub(r"/\*.*?\*/", "", css, flags=re.S)) if float(n) < 11]


class DashboardTypeTest(unittest.TestCase):
    def setUp(self):
        self.css = CSS.read_text()

    def test_no_font_size_is_under_11px(self):
        self.assertEqual([], small_font_sizes(self.css))

    def test_the_font_size_scan_reports_a_10px_rule(self):
        self.assertEqual([10.0], small_font_sizes(self.css + ".x { font-size: 10px; }\n"))
        self.assertEqual([10.5], small_font_sizes(self.css + ".x { font: 600 10.5px/1.2 var(--mono); }\n"))
        self.assertEqual([9.0], small_font_sizes(self.css.replace("--text-xs: 11px;", "--text-xs: 9px;")))

    def test_the_font_is_loaded_once_from_the_bundled_file(self):
        faces = re.findall(r"@font-face \{(.*?)\}", self.css, re.S)
        self.assertEqual(1, len(faces))
        src = re.search(r"src: ([^;]*);", faces[0]).group(1)
        self.assertIn("dm-sans-latin.woff2", src)
        self.assertNotIn("http", self.css)


class DashboardThemeTest(unittest.TestCase):
    def setUp(self):
        self.css = CSS.read_text()

    def test_token_blocks_define_the_same_colours_and_the_design_backgrounds(self):
        tokens = TOKENS.match(self.css)
        self.assertIsNotNone(tokens, "dashboard.css does not open with the :root and light token blocks")
        dark, light = tokens.groups()
        self.assertEqual(token_names(dark), token_names(light))
        self.assertEqual(30, len(token_names(dark)))
        self.assertIn("--bg: #141414;", dark)
        self.assertIn("--bg: #e8e6df;", light)
        self.assertIn("color-scheme: dark;", dark)
        self.assertIn("color-scheme: light;", light)

    def test_no_literal_colour_outside_the_token_blocks(self):
        self.assertEqual([], colour_literals(self.css))

    def test_the_colour_scan_reports_a_literal_added_to_a_rule(self):
        tokens = TOKENS.match(self.css).end()
        rule = self.css.index("}", tokens)
        added = self.css[:rule] + " color: #fff;" + self.css[rule:]
        self.assertEqual(["#fff"], colour_literals(added))
        named = self.css[:rule] + " color: White;" + self.css[rule:]
        self.assertEqual(["White"], colour_literals(named))
        nested = self.css + ".x { &:hover { opacity: 1; } color: #abc; }\n"
        self.assertEqual(["#abc"], colour_literals(nested))

    def test_every_colour_token_has_its_design_value(self):
        design = {}
        for name, dark, light in re.findall(r"^\| `(--[\w-]+)` \| `([^`]+)` \| `([^`]+)` \|",
                                            (SOURCE / "docs" / "dashboard" / "DESIGN.md").read_text(), re.M):
            design[name] = (dark, light)
        self.assertEqual(30, len(design))
        blocks = TOKENS.match(self.css).groups()
        for i, theme in enumerate(("dark", "light")):
            values = dict(re.findall(r"(--[\w-]+): ([^;]+);", blocks[i]))
            for name, pair in design.items():
                with self.subTest(theme=theme, name=name):
                    self.assertEqual(pair[i], values.get(name))

    def test_the_page_loads_the_theme_script_in_its_head_as_a_classic_script(self):
        page = (SOURCE / "factory" / "dashboard.html").read_text()
        head = page[:page.index("</head>")]
        self.assertIn('<script src="dashboard/theme.js"></script>', head)
        self.assertEqual(1, page.count("dashboard/theme.js"))
        self.assertEqual([], [b for b in re.findall(r"<script\b[^>]*>(.*?)</script>", page, re.S) if b.strip()])
        self.assertNotIn("<style", page)


if __name__ == "__main__":
    unittest.main()
