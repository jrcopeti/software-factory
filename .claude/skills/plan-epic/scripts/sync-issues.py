#!/usr/bin/env python3
"""Make the repo's GitHub issues match the Steps table of an epic's PLAN.md.

Usage:
  sync-issues.py <docs/<topic>/PLAN.md> [--no-factory 6c,6d] [--yes]

One issue per step, titled "<PREFIX>-<#>-<name>", with the step's Summary, Tasks,
Done when and Status in the body, in the repo that holds the plan. The table has
the columns Prefix | # | Step | Summary | Tasks | Done when | Status, and every row
carries the plan's prefix: three capital letters no other docs/*/PLAN.md uses.
Every Summary is one plain paragraph of 15 to 30 words, split on whitespace, with
no <ol>, <li> or <br>. A plan in an older table is converted first with
convert-table.py. A new issue for a
step that isn't done gets the queue label (`labels.queue` in the repo's
factory/config.json) unless the step is in --no-factory (a step only the owner
can do); a step in --no-factory loses the label. The script never adds the
label to an existing issue, so a job the owner rejected stays out of the queue.
A done step's open issue is closed; a done step with no issue gets none. An
issue whose step left the plan is closed with a comment. A closed issue whose step isn't done is reported, never reopened.

Without --yes it prints what it would do and changes nothing.
"""

import json
import re
import subprocess
import sys
from pathlib import Path


def die(msg):
    print(f"sync-issues: {msg}", file=sys.stderr)
    sys.exit(1)


CWD = None  # the plan's repo; gh acts on it, not on the current directory
LABEL = None  # labels.queue from the plan's repo's factory/config.json


def queue_label(top):
    path = Path(top) / "factory" / "config.json"
    try:
        label = json.loads(path.read_text())["labels"]["queue"]
    except (OSError, ValueError, KeyError, TypeError):
        die(f"can't read labels.queue from {path}")
    if not isinstance(label, str) or not label.strip() or label != label.strip() or "," in label:
        die(f"labels.queue in {path} must be a label name, with no comma or surrounding spaces")
    return label


def gh(*args):
    res = subprocess.run(["gh", *args], cwd=CWD, capture_output=True, text=True)
    if res.returncode != 0:
        die(f"gh {' '.join(args[:2])} failed: {res.stderr.strip()}")
    return res.stdout


def cells(line):
    parts = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip().replace("\\|", "|") for c in parts[1:-1]]


def steps_table(lines):
    """The lines of the table under '## Steps', or None when there is none."""
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s+Steps\s*$", l)), None)
    if start is None:
        return None
    table = []
    for l in lines[start + 1:]:
        if l.startswith("## "):
            break
        if l.startswith("|"):
            table.append(l)
        elif table:
            break
    return table if len(table) >= 3 else None


def parse_steps(plan):
    lines = plan.read_text().splitlines()
    if not any(re.match(r"^##\s+Steps\s*$", l) for l in lines):
        die(f"{plan} has no '## Steps' heading")
    table = steps_table(lines)
    if table is None:
        die(f"{plan} has no Steps table under '## Steps'")
    head = [h.lower() for h in cells(table[0])]
    convert = f"convert it with .claude/skills/plan-epic/scripts/convert-table.py {plan} <PREFIX>"
    if "not done" in head:
        die(f"the Steps table has a 'not done' column, which is no longer read; {convert}")
    if "prefix" not in head:
        die(f"the Steps table has no 'prefix' column; {convert}")
    if "description" in head:
        die(f"the Steps table has a 'description' column, which is now 'tasks'; {convert}")
    if "summary" not in head:
        die(f"the Steps table has no 'summary' column; {convert}")
    for col in ("#", "step", "tasks", "done when", "status"):
        if col not in head:
            die(f"the Steps table needs a '{col}' column; it has: {', '.join(head)}")
    idx = {h: head.index(h) for h in head}
    steps = []
    for row in table[2:]:
        c = cells(row)
        if len(c) != len(head):
            die(f"row has {len(c)} cells, the header {len(head)}: {row}")
        prefix = c[idx["prefix"]]
        if not re.fullmatch(r"[A-Z]{3}", prefix):
            die(f"the Prefix of step {c[idx['#']]} must be three capital letters, not {prefix!r}")
        if steps and prefix != steps[0]["prefix"]:
            die(f"step {c[idx['#']]} has the prefix {prefix}, but step {steps[0]['num']} has {steps[0]['prefix']}: "
                "every row of a plan has the same prefix")
        summary = c[idx["summary"]]
        words = len(summary.split())
        if not summary:
            die(f"the Summary of step {c[idx['#']]} is empty")
        if not 15 <= words <= 30:
            die(f"the Summary of step {c[idx['#']]} has {words} words, not 15 to 30")
        tag = next((t for t in ("<ol>", "<li>", "<br>") if t in summary), None)
        if tag:
            die(f"the Summary of step {c[idx['#']]} holds {tag}: it is one plain paragraph")
        name = c[idx["step"]].replace("**", "").rstrip(":").rstrip(".").strip()
        steps.append({"prefix": prefix, "num": c[idx["#"]], "name": name, "summary": summary,
                      "tasks": render(c[idx["tasks"]]).strip(),
                      "done_when": render(c[idx["done when"]]), "status": c[idx["status"]]})
    return steps


def prefixes(plan):
    """The Prefix cells of a plan's Steps table; none when it has no table or no Prefix column."""
    table = steps_table(plan.read_text().splitlines())
    if table is None:
        return set()
    head = [h.lower() for h in cells(table[0])]
    if "prefix" not in head:
        return set()
    i = head.index("prefix")
    return {c[i] for c in map(cells, table[2:]) if len(c) > i}


def render(text):
    """A cell as Markdown: its one <ol> becomes a numbered list, and each other <br> a newline.
    Tags inside a backtick code span stay as they are. Any other list markup stops the script."""
    tokens = []
    for part in re.split(r"(`[^`]*`)", text):
        tokens += [part] if part.startswith("`") else re.split(r"(<ol>|</ol>|<li>|</li>|<br>)", part)

    def bad(why):
        die(f"a cell's list markup {why}; a cell holds at most one <ol> of <li> items: {text}")

    before, items, after, item, place = [], [], [], None, "before"
    for t in tokens:
        if place == "before":
            if t == "<ol>":
                place = "list"
            elif t in ("</ol>", "<li>", "</li>"):
                bad(f"has {t} outside an <ol>")
            else:
                before.append("\n" if t == "<br>" else t)
        elif place == "list":
            if t == "<li>":
                if item is not None:
                    bad("opens an <li> before the last one is closed")
                item = []
            elif t == "</li>":
                if item is None:
                    bad("closes an <li> that was not opened")
                items.append("".join(item).strip())
                item = None
            elif t == "</ol>":
                if item is not None:
                    bad("closes the <ol> with an <li> still open")
                place = "after"
            elif item is not None:
                if t == "<ol>":
                    bad("nests an <ol>")
                item.append("\n   " if t == "<br>" else t)
            elif t.strip():
                bad(f"has {t.strip()!r} between its items")
        elif t in ("<ol>", "</ol>", "<li>", "</li>"):
            bad(f"has {t} after the </ol>")
        else:
            after.append("\n" if t == "<br>" else t)
    if place == "list":
        bad("never closes the <ol>")
    if place == "before":
        return "".join(before)
    numbered = "\n".join(f"{n}. {i}" for n, i in enumerate(items, 1))
    return "\n\n".join(b for b in ("".join(before).strip(), numbered, "".join(after).strip()) if b)


def is_done(status):
    return re.match(r"[^a-z]*done\b", status.lower()) is not None


def marker(plan_rel, num):
    return f"<!-- epic:{plan_rel} step:{num} -->"


def body(plan_rel, s):
    return (f"{marker(plan_rel, s['num'])}\n"
            f"Epic: {plan_rel}, step {s['num']}\n\n"
            f"## Summary\n{s['summary']}\n\n"
            f"## Tasks\n{s['tasks']}\n\n"
            f"## Done when\n{s['done_when']}\n\n"
            f"## Status\n{s['status']}\n")


def main(argv):
    yes = "--yes" in argv
    argv = [a for a in argv if a != "--yes"]
    no_factory = set()
    if "--no-factory" in argv:
        i = argv.index("--no-factory")
        if i + 1 >= len(argv):
            die("--no-factory needs a comma-separated list of step numbers")
        no_factory = {n.strip() for n in argv[i + 1].split(",") if n.strip()}
        del argv[i:i + 2]
    if len(argv) != 1:
        die(__doc__.strip())
    plan = Path(argv[0]).resolve()
    if not plan.is_file():
        die(f"no such file: {argv[0]}")
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=plan.parent,
                         capture_output=True, text=True).stdout.strip()
    if not top:
        die(f"{argv[0]} isn't inside a git repo")
    global CWD, LABEL
    CWD = top
    LABEL = queue_label(top)
    plan_rel = str(plan.relative_to(Path(top).resolve()))
    steps = parse_steps(plan)
    prefix = steps[0]["prefix"] if steps else None
    for other in sorted(Path(top).glob("docs/*/PLAN.md")):
        if other.resolve() != plan and prefix in prefixes(other):
            die(f"{other.relative_to(top)} also uses the prefix {prefix}: every plan needs its own")
    nums = {s["num"] for s in steps}
    unknown = no_factory - nums
    if unknown:
        die(f"--no-factory names steps not in the plan: {', '.join(sorted(unknown))}")

    # Every issue, paginated; the REST list includes PRs, which are dropped.
    pages = gh("api", "--paginate", "repos/{owner}/{repo}/issues?state=all&per_page=100",
               "--jq", '.[] | select(.pull_request | not) | {number, title, body, state, labels: [.labels[].name]}')
    issues = [json.loads(l) for l in pages.splitlines() if l.strip()]
    head = f"<!-- epic:{plan_rel} step:"
    by_step = {}
    for i in issues:
        first = (i["body"] or "").split("\n", 1)[0]
        if first.startswith(head):
            num = first[len(head):].split(" ", 1)[0]
            if num in by_step:
                die(f"step {num} has two issues, #{by_step[num]['number']} and #{i['number']}: close one")
            i["state"] = i["state"].upper()
            by_step[num] = i

    actions = []
    for s in steps:
        done = is_done(s["status"])
        title, want_body = f"{s['prefix']}-{s['num']}-{s['name']}", body(plan_rel, s)
        want_label = not done and s["num"] not in no_factory
        i = by_step.get(s["num"])
        if i is None:
            if done:
                print(f"skip    step {s['num']}: done, no issue")
                continue
            args = ["issue", "create", "--title", title, "--body", want_body]
            if want_label:
                args += ["--label", LABEL]
            actions.append((f"create  step {s['num']}: {title}" + (f" [{LABEL}]" if want_label else ""), args))
            continue
        n = str(i["number"])
        has_label = LABEL in i["labels"]
        if i["title"] != title or (i["body"] or "").strip() != want_body.strip():
            actions.append((f"update  #{n} step {s['num']}: {title}", ["issue", "edit", n, "--title", title, "--body", want_body]))
        if s["num"] in no_factory and has_label and i["state"] == "OPEN":
            actions.append((f"label   #{n} step {s['num']}: remove {LABEL}", ["issue", "edit", n, "--remove-label", LABEL]))
        if done and i["state"] == "OPEN":
            actions.append((f"close   #{n} step {s['num']}: done", ["issue", "close", n, "--comment", f"Done: {s['status']}"]))
        if not done and i["state"] != "OPEN":
            print(f"warn    #{n} step {s['num']}: the issue is closed, but PLAN.md says {s['status']!r}; "
                  "update the plan, or reopen it by hand")
    for num, i in sorted(by_step.items()):
        if num not in nums and i["state"] == "OPEN":
            n = str(i["number"])
            actions.append((f"close   #{n} step {num}: no longer in the plan",
                            ["issue", "close", n, "--comment", f"Step {num} was removed from {plan_rel}."]))

    if not actions:
        print("in sync: nothing to do")
        return
    for desc, args in actions:
        print(desc)
        if yes:
            out = gh(*args).strip()
            if out:
                print(f"        {out}")
    if not yes:
        print(f"\ndry run: {len(actions)} change(s). Run again with --yes to apply.")


if __name__ == "__main__":
    main(sys.argv[1:])
