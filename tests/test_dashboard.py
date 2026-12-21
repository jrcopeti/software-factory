"""factory/bin/dashboard: stable per-project port, localhost only, serves factory/."""

import errno
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from tests.dashboard_page import load, source
from tests.git_env import clean_env

SOURCE = Path(__file__).resolve().parents[1]
SCRIPT = SOURCE / "factory" / "bin" / "dashboard"
URL_RE = re.compile(r"^http://127\.0\.0\.1:(\d+)/dashboard\.html$")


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

    def launch(self, *args):
        proc = subprocess.Popen([sys.executable, str(self.factory / "bin" / "dashboard"), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        url = proc.stdout.readline().strip()
        self.assertRegex(url, URL_RE)
        return url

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
        server = self.mod.bind(first, self.factory)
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
            server = self.mod.bind(first, self.factory)
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[1], first + 1)

    def test_wraps_and_full_range_exits(self):
        first = self.free_ports(3)
        self.mod.LOW, self.mod.HIGH = first, first + 2
        holder = socket.socket()
        self.addCleanup(holder.close)
        holder.bind(("127.0.0.1", first + 2))
        server = self.mod.bind(first + 2, self.factory)
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[1], first)
        more = []
        for p in (first + 1,):
            s = socket.socket()
            more.append(s)
            self.addCleanup(s.close)
            s.bind(("127.0.0.1", p))
        with self.assertRaises(SystemExit) as cm:
            self.mod.bind(first, self.factory)
        self.assertNotEqual(cm.exception.code, 0)

    def test_binds_loopback_only(self):
        server = self.mod.bind(self.mod.port_for("/x"), self.factory)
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


def js_function(src, name):
    """The text of `function name(...) {...}` up to the next top-level closing brace."""
    m = re.search(r"^(?:export )?(?:async )?function %s\(.*?^}" % name, src, re.S | re.M)
    assert m, name
    return m.group(0)


class DashboardBrainLineTest(unittest.TestCase):
    def setUp(self):
        self.src = source()

    def test_card_shows_the_short_commit_and_count_with_paths_only_in_the_title(self):
        line = js_function(self.src, "brainLine")
        self.assertIn("brain @ ${esc(brain.commit.slice(0, 7))}", line)
        self.assertIn("files used", line)
        self.assertIn("title=\"${esc(paths.join(", line)
        self.assertNotIn("<a ", line)
        self.assertIn("job.brain?.commit ? brainLine(job.brain) : ''", js_function(self.src, "card"))


class DashboardProseTest(unittest.TestCase):
    def test_the_build_column_lists_prose(self):
        src = source()
        self.assertIn("stages: ['build', 'prose', 'gate']", src)
        self.assertIn("'prose'", re.search(r"const LIVE = .*", src).group(0))
        self.assertIn("'build.md', 'prose.md'", src)


class DashboardVersionTest(unittest.TestCase):
    def setUp(self):
        self.src = source()

    def test_version_element_after_logo_set_by_text_content(self):
        self.assertIn("fetchText('installed.json')", self.src)
        self.assertLess(self.src.index('class="logo"'), self.src.index('id="version"'))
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


class DashboardResolverBadgeTest(unittest.TestCase):
    """The resolver badge comes from dashboard.html's text; the repo has no JS runner."""

    def setUp(self):
        self.src = source()
        self.badge = js_function(self.src, "resolverBadge")

    def test_no_badge_without_resolver_bases(self):
        self.assertIn("job.resolver_bases", self.badge)
        self.assertIn("(job.resolver_bases || []).forEach", self.badge)

    def test_flashes_while_small_conflict_is_set_and_the_report_is_missing(self):
        self.assertIn("job.small_conflict && i === lines.length - 1 && lines[i] === null", self.badge)
        self.assertIn(">resolver</span>", self.badge)
        self.assertRegex(self.src, r"\.chip\.resolver-run \{ animation: pulse ")

    def test_report_first_line_is_green_for_resolved_and_red_otherwise(self):
        self.assertIn("startsWith('RESOLVED ') ? 'PASS' : 'bad'", self.badge)
        self.assertIn('title="${esc(line)}"', self.badge)

    def test_report_text_is_escaped_in_label_and_title(self):
        self.assertIn(">${esc(label)}</span>", self.badge)
        self.assertEqual(1, self.badge.count("esc(line)"))

    def test_no_report_and_no_small_conflict_means_no_badge(self):
        self.assertIn("} else return", self.badge)

    def test_empty_first_line_gets_a_label_instead_of_a_blank_chip(self):
        self.assertIn("lines[i].trim() || 'resolver report empty'", self.badge)

    def test_chips_stay_on_one_line_and_the_label_column_fits_res_10(self):
        chip = re.search(r"\n  \.chip \{(.*?)\}", self.src, re.S).group(1)
        self.assertIn("white-space: nowrap", chip)
        self.assertRegex(self.src, r"\.round \.r \{[^}]*width: 38px; flex: none;")

    def test_each_attempt_gets_its_own_res_row(self):
        self.assertIn('<span class="r">Res ${i + 1}</span>', self.badge)

    def test_card_uses_the_badge_and_fetches_reports_with_fetch_first(self):
        self.assertIn("resolverBadge(job, await resolverLines(job))", js_function(self.src, "render"))
        self.assertIn("${resolver}", js_function(self.src, "card"))
        self.assertIn("fetchFirst(`jobs/${job.id}/resolver-${n}.md`)", js_function(self.src, "resolverLines"))

    def test_reduced_motion_stops_the_flash(self):
        rule = re.search(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\}", self.src).group(1)
        self.assertIn(".chip.resolver-run", rule)

    def test_drawer_lists_the_report_with_the_intake_files_and_order_is_unchanged(self):
        order = re.search(r"const ORDER = \[(.*?)\]", self.src).group(1)
        self.assertNotIn("resolver", order)
        self.assertIn("resolver-<k>.md", js_function(self.src, "fileRank"))

    def test_drawer_ranks_each_rounds_decision_in_the_decision_slot(self):
        order = re.search(r"const ORDER = \[(.*?)\]", self.src).group(1)
        self.assertIn("'prose.md', 'decision.md', 'rejection.md'", order)
        rank = js_function(self.src, "fileRank")
        self.assertIn("path.match(/^decision-(\\d+)\\.md$/)", rank)
        self.assertIn("return [0, ORDER.indexOf('decision.md') - 1 / (Number(decision[1]) + 1), path]", rank)


class DashboardChipsTest(unittest.TestCase):
    """The routed-reviewer chips come from dashboard.html's text; the repo has no JS runner."""

    HTML = source()

    def test_short_labels_code_and_spec(self):
        short = re.search(r"const SHORT = \{(.*?)\}", self.HTML).group(1)
        self.assertIn("code: 'code'", short)
        self.assertIn("spec: 'spec'", short)

    def test_round_order_has_review_spec_after_review_code(self):
        self.assertIn("'review-code', 'review-spec',", self.HTML)

    def test_mutant_chip_is_mut_and_its_review_follows_adversarial(self):
        short = re.search(r"const SHORT = \{(.*?)\}", self.HTML).group(1)
        self.assertIn("mutant: 'mut'", short)
        self.assertIn("'review-adversarial', 'review-mutant',", self.HTML)

    def test_chip_classes_for_every_verdict(self):
        for cls in ("PASS", "CHANGES", "FAIL", "wait"):
            self.assertIn(f".chip.{cls}", self.HTML)


class DashboardColumnWidthTest(unittest.TestCase):
    """Columns keep 360px above 640px; text pins, as the repo has no browser runner."""

    def setUp(self):
        self.src = source()
        self.phone = re.search(r"@media \(max-width: 640px\) \{(.*?)\n  \}", self.src, re.S).group(1)

    def rule(self, selector, src=None):
        return re.search(r"\n\s*" + re.escape(selector) + r" \{(.*?)\}", src or self.src, re.S).group(1)

    def test_board_columns_keep_360px_and_scroll_sideways(self):
        board = self.rule(".board")
        self.assertIn("repeat(7, minmax(360px, 1fr))", board)
        self.assertIn("overflow-x: auto", board)
        self.assertIn("min-width: 360px", self.rule(".col"))

    def test_the_four_column_wrap_is_gone(self):
        self.assertNotIn("max-width: 1100px", self.src)

    def test_phone_width_is_one_column_with_no_minimum_and_no_arrows(self):
        board = self.rule(".board", self.phone)
        self.assertIn("grid-template-columns: minmax(0, 1fr)", board)
        self.assertNotIn("360px", board)
        self.assertIn("min-width: 0", self.rule(".col, .card", self.phone))
        self.assertIn("display: none", self.rule(".col-head::after", self.phone))

    def test_chips_grow_but_never_shrink_and_rows_wrap(self):
        chip = self.rule(".chip")
        self.assertIn("flex: 1 0 auto", chip)
        for gone in ("flex: 1;", "min-width: 0", "text-overflow: ellipsis", "flex-shrink"):
            self.assertNotIn(gone, chip)
        self.assertIn("flex-wrap: wrap", self.rule(".round"))

    def test_only_the_resolver_chip_shrinks_and_clips_its_report_line(self):
        self.assertIn('<div class="round res"><span class="r">Res ${i + 1}</span>${chip}</div>',
                      js_function(self.src, "resolverBadge"))
        res = self.rule(".round.res .chip")
        for rule in ("flex: 1 1 0", "min-width: 0", "overflow: hidden", "text-overflow: ellipsis"):
            self.assertIn(rule, res)

    def test_rows_never_widen_the_rounds_grid_track(self):
        self.assertIn("display: grid", self.rule(".rounds"))
        self.assertIn("min-width: 0", self.rule(".round"))


class DashboardStatusBadgesTest(unittest.TestCase):
    """Builder and prose badges, card order, resolver tags; text pins, as the repo has no JS runner."""

    def setUp(self):
        self.src = source()
        self.stage = js_function(self.src, "stageBadge")
        self.card = js_function(self.src, "card")

    def test_pulses_on_its_own_stage_whatever_the_file_says(self):
        self.assertIn("job.stage === stage", self.stage)
        self.assertLess(self.stage.index("job.stage === stage"), self.stage.index("line === null"))
        self.assertIn('class="chip stage-run"', self.stage)
        self.assertRegex(self.src, r"\.chip\.stage-run \{ animation: pulse 1\.6s ease-in-out infinite; \}")

    def test_green_on_exactly_status_ready_else_red_with_the_full_line_in_title(self):
        self.assertIn("text === 'STATUS: READY' ? 'PASS' : 'bad'", self.stage)
        self.assertIn('title="${esc(text)}">${label}</span>', self.stage)
        self.assertIn("`${stage}.md empty`", self.stage)

    def test_no_file_and_idle_stage_means_no_badge(self):
        self.assertIn("if (line === null) return ''", self.stage)

    def test_render_fetches_both_files_and_keeps_the_resolver_call(self):
        render = js_function(self.src, "render")
        self.assertIn("stageBadge(job, 'build', 'builder', await fetchFirst(`jobs/${job.id}/build.md`))", render)
        self.assertIn("stageBadge(job, 'prose', 'prose', await fetchFirst(`jobs/${job.id}/prose.md`))", render)
        self.assertIn("resolverBadge(job, await resolverLines(job))", render)

    def test_card_rows_are_builder_then_rounds_then_resolver_rows_in_one_block(self):
        order = ['class="links"', 'class="rounds"', '<span class="r">B</span>${stages}', "${rounds.join('')}", "${resolver}", 'class="meta"', "${brain}"]
        at = [self.card.index(x) for x in order]
        self.assertEqual(at, sorted(at))
        self.assertNotIn("badges", self.card)

    def test_blocked_resolver_reads_resolve_blocked_with_the_line_in_title(self):
        badge = js_function(self.src, "resolverBadge")
        self.assertIn("line.startsWith('BLOCKED') ? 'RESOLVE: BLOCKED' : line", badge)
        self.assertIn('title="${esc(line)}">${esc(label)}</span>', badge)
        self.assertNotIn("resolver-badge", badge)

    def test_drawer_tags_blocked_and_keeps_the_why_as_first_paragraph(self):
        md = js_function(self.src, "markdown")
        self.assertIn("'RESOLVE: BLOCKED'", md)
        self.assertIn("<p>${inline(first.slice(8).trim())}</p>", md)
        self.assertLess(md.index("<p>${inline(first.slice(8)"), md.index("while (i < lines.length"))

    def test_tone_knows_resolved_and_blocked(self):
        tone = js_function(self.src, "tone")
        self.assertIn(r"/^RESOLVED \S+$/.test(first)) return 'good'", tone)
        self.assertIn(r"/^BLOCKED:/.test(first)) return 'stop'", tone)

    def test_every_pulsing_class_stops_under_reduced_motion(self):
        rule = re.search(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\}", self.src).group(1)
        pulsing = re.findall(r"(\.[\w.-]+) \{ animation: (?:pulse|breathe)", self.src)
        self.assertIn(".chip.stage-run", pulsing)
        for cls in pulsing:
            self.assertIn(cls, rule)


class DashboardMergeStateTest(unittest.TestCase):
    def setUp(self):
        self.src = source()
        self.card = js_function(self.src, "card")

    def test_tone_is_green_only_for_open_mergeable_and_red_only_for_open_conflicting(self):
        tone = js_function(self.src, "mergeTone")
        self.assertIn("if (pr?.state !== 'OPEN') return ''", tone)
        self.assertIn("pr.mergeable === 'MERGEABLE' ? 'good' : pr.mergeable === 'CONFLICTING' ? 'bad' : ''", tone)

    def test_fetch_helper_catches_everything_and_returns_null(self):
        fetch = js_function(self.src, "prState")
        self.assertIn("fetch(`pr-state/${n}`", fetch)
        self.assertIn(".catch(() => null)", fetch)
        self.assertIn("if (!pending.has(n))", fetch)  # one request per PR at a time
        self.assertIn(".finally(() => pending.delete(n))", fetch)
        self.assertIn("if (last && Date.now() - last.at < PR_STATE_MIN_MS) return Promise.resolve(last.state)", fetch)
        self.assertIn("answered.set(n, { at: Date.now(), state })", fetch)  # failures too
        self.assertLess(fetch.index("answered.get(n)"), fetch.index("pending.has(n)"))

    def test_hint_is_a_green_merge_a_red_conflict_or_an_uncoloured_merge(self):
        word = js_function(self.src, "mergeWord")
        self.assertIn("""<span class="${tone ? `merge-${tone}` : ''}">${tone === 'bad' ? 'Conflict' : 'Merge'}</span>""", word)
        self.assertIn("${mergeWord(tone)} PR #${job.pr} on GitHub<br>", self.card)
        self.assertIn("or give feedback: /factory &lt;anything&gt;", self.card)
        self.assertIn(".merge-good { color: var(--pass); }", self.src)
        self.assertIn(".merge-bad { color: var(--human); }", self.src)

    def test_approved_flag_is_green_red_or_neutral_and_needs_human_keeps_your_call(self):
        flag = js_function(self.src, "approvedFlag")
        self.assertIn("""tone === 'good' ? '<span class="flag approved">MERGE IT</span>'""", flag)
        self.assertIn("""tone === 'bad' ? '<span class="flag">CONFLICT</span>'""", flag)
        self.assertIn("""'<span class="flag neutral">MERGE IT</span>'""", flag)
        self.assertIn("job.stage === 'approved'\n      ? approvedFlag(tone)", self.card)
        self.assertIn("""'<span class="flag">your call</span>'""", self.card)
        self.assertIn(".flag.neutral { color: var(--muted); }", self.src)

    def test_cards_draw_before_any_pr_state_and_are_filled_in_when_each_fetch_resolves(self):
        render = js_function(self.src, "render")
        self.assertNotIn("prState", render)
        self.assertNotIn("Promise.all", render)
        self.assertLess(render.index("$('board').innerHTML = html"), render.index("fillMergeStates()"))
        fill = js_function(self.src, "fillMergeStates")
        self.assertIn("prState(job.pr).then((state) => {", fill)
        self.assertNotIn("await", fill)
        self.assertIn("if (!el.isConnected) return", fill)  # a redrawn or removed card is left alone
        self.assertIn("flag.outerHTML = approvedFlag(tone)", fill)
        self.assertIn("word.outerHTML = mergeWord(tone)", fill)
        self.assertIn("cardStates.get(job.id)", render)

    def test_drawer_chip_is_green_red_or_absent(self):
        drawer = js_function(self.src, "refreshDrawer")
        self.assertIn("if (job.pr) prState(job.pr).then((state) => {", drawer)
        self.assertNotIn("await prState", drawer)  # the file list must not wait on gh
        self.assertIn("const merge = mergeTone(state)", drawer)
        self.assertIn("$('d-links').innerHTML = drawerLinks(job)", drawer)
        self.assertIn("(drawerChips.get(job.id) || '')", js_function(self.src, "drawerLinks"))
        self.assertIn("drawerChips.set(job.id, chip)", drawer)
        self.assertNotRegex(drawer, r"\b(const|let|var) tone\b")  # tone() is called further down
        self.assertLess(drawer.index("$('d-links').innerHTML = drawerLinks(job)"), drawer.index("prState(job.pr)"))
        self.assertLess(drawer.index("prState(job.pr)"), drawer.index("await listFiles"))
        self.assertIn("""merge === 'good' ? '<span class="chip PASS">Merge</span>' : merge === 'bad' ? '<span class="chip bad">Conflict</span>' : ''""", drawer)
        self.assertIn("drawerChips.set(job.id, chip)\n    if (openJobId === job.id) $('d-links').innerHTML = drawerLinks(job)", drawer)
        self.assertNotIn("await findTour", drawer)  # the links and the file list must not wait on the tour check
        self.assertLess(drawer.index("drawerLinks(job)"), drawer.index("Merge</span>"))

    def test_state_is_fetched_only_for_owner_cards_with_a_pr_and_for_the_drawer(self):
        self.assertEqual(self.src.count("prState("), 3)  # the definition and the two sites
        self.assertIn("if (!job.pr || (job.stage !== 'approved' && job.stage !== 'needs-human')) continue",
                      js_function(self.src, "fillMergeStates"))
        self.assertIn("prState(job.pr)", js_function(self.src, "refreshDrawer"))


class DashboardModulesTest(unittest.TestCase):
    def test_every_dashboard_file_is_installed_and_the_page_loads_main_as_a_module(self):
        files = json.loads((SOURCE / "manifest.json").read_text())["files"]
        dashboard = [f"factory/dashboard/{p.name}" for p in sorted((SOURCE / "factory" / "dashboard").iterdir())]
        self.assertEqual([], [f for f in dashboard if f not in files])
        self.assertEqual(1, source().count('<script type="module" src="dashboard/main.js">'))


if __name__ == "__main__":
    unittest.main()
