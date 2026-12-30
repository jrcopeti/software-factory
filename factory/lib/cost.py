"""A job's cost, from the Claude Code transcripts, and its elapsed time."""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from lib.config import CONFIG, REPO
from lib.store import job_dir
from lib.tools import Refused


def transcripts_dir():
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO))


TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
MAX_TOKENS = 10 ** 12  # no one reply comes near this; a larger count is a bad line, not a cost


def entries(f):
    """The JSON objects of a transcript, one per line, passing over any line that is not one."""
    for line in f:
        try:
            entry = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(entry, dict):
            yield entry


OPEN, CLOSE = "<system-reminder", "</system-reminder"


def is_tag(text, at, name):
    """Whether the tag name at `at` ends there, at a `>` or a space, so `<system-reminders>` is not one."""
    nxt = text[at + len(name):at + len(name) + 1]
    return nxt == ">" or nxt.isspace()


def drop_reminders(text):
    """text without its closed `<system-reminder>` blocks, in time linear in its length.

    Each closing tag closes the last opening tag before it, and either can carry attributes, such as an
    id, that hold no `>`. A closing tag whose `>` does not come before the next `<` closes nothing. Text outside a closed block stays, so a prompt that only mentions the tag keeps
    the rest of its words. A reminder that quotes a closing tag ends there: no factory prompt does.
    """
    kept, i, pos, low = [], 0, 0, 0  # an opening tag before `low` is closed already, or has no close
    while (close := text.find(CLOSE, pos)) >= 0:
        pos = close + 1
        if not is_tag(text, close, CLOSE):
            continue
        # The tag's own `>` comes before the next `<`, so each search covers its own stretch of the text.
        next_lt = text.find("<", pos)
        end = text.find(">", close, next_lt if next_lt >= 0 else len(text))
        if end < 0:
            continue
        start = text.rfind(OPEN, low, close)
        while start >= 0 and not is_tag(text, start, OPEN):
            start = text.rfind(OPEN, low, start)
        if start >= 0:
            kept.append(text[i:start])
            i = end + 1
        pos = low = end + 1
    kept.append(text[i:])
    return " ".join(kept)


def prompt_text(entry):
    """The text of a user line without its `<system-reminder>` blocks, or None when no text is left.

    In a list, each text block loses its own reminders, so a tag in one block can't reach into the next.
    """
    msg = entry.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, list):
        content = " ".join(drop_reminders(b["text"]) for b in content
                           if isinstance(b, dict) and isinstance(b.get("text"), str))
    elif isinstance(content, str):
        content = drop_reminders(content)
    else:
        return None
    return content if content.strip() else None


def count(value):
    """A token count as a whole number, with a missing or null one as 0, or None when it is odd."""
    if value is None:
        return 0
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_TOKENS:
        return value
    return None


def reply_usage(entry):
    """(id, model, counts) of an assistant line, or None when it lacks one of them or a count is odd.

    counts holds the four TOKEN_KEYS and `write_1h`, the part of the cache writes kept for an hour.
    """
    msg = entry.get("message")
    if not isinstance(msg, dict):
        return None
    usage, msg_id, model = msg.get("usage"), msg.get("id"), msg.get("model")
    if not (usage and isinstance(usage, dict) and isinstance(msg_id, str) and isinstance(model, str)):
        return None
    split = usage.get("cache_creation") or {}
    if not isinstance(split, dict):
        return None
    counts = {k: count(usage.get(k)) for k in TOKEN_KEYS}
    counts["write_1h"] = count(split.get("ephemeral_1h_input_tokens"))
    if None in counts.values() or counts["write_1h"] > counts["cache_creation_input_tokens"]:
        return None
    return msg_id, model, counts


def job_usage(path, needles):
    """The counts of each reply in one transcript, by message id, or {} when it is not one of the job's.

    The prompt is the first user line before the first reply (an assistant line `reply_usage` reads)
    that has text outside `<system-reminder>` blocks and is not `isMeta`; the transcript is the job's
    when it names one of the needles. When no such line comes before the first reply, the transcript is
    the job's when any `isMeta` user line before it names one: a skill-run agent's prompt is `isMeta`,
    and can follow another `isMeta` line. Attachments, reminders and lines that can't be read are passed over.
    """
    usage_by_message = {}
    try:
        if not path.is_file():  # a pipe would block the read, and so every `job next`
            return {}
        with path.open(encoding="utf-8", errors="replace") as f:
            lines = entries(f)
            prompt, meta_texts = None, []
            for entry in lines:
                if entry.get("type") == "assistant":
                    reply = reply_usage(entry)
                    if reply:
                        usage_by_message[reply[0]] = reply[1:]
                        break
                    continue
                text = prompt_text(entry) if entry.get("type") == "user" else None
                if text is None:
                    continue
                if not entry.get("isMeta"):
                    prompt = text
                    break
                meta_texts.append(text)
            if not any(n in t for t in ([prompt] if prompt is not None else meta_texts) for n in needles):
                return {}
            for entry in lines:
                if entry.get("type") == "assistant":
                    reply = reply_usage(entry)
                    if reply:
                        usage_by_message[reply[0]] = reply[1:]
    except OSError:
        return {}
    return usage_by_message


def cost_and_tokens(job):
    """(cost, tokens) of every subagent whose prompt names this job's folder.

    cost is the API-equivalent cost in dollars, rounded to cents. tokens holds the input, output, cache_write
    and cache_read counts of the same replies, with cache_write covering both the 5-minute and the hour writes.

    Claude Code writes each subagent's messages, with model and token usage, to
    <config>/projects/<project>/<session>/subagents/agent-<id>.jsonl. Every
    factory prompt names `Job folder: <path>`, which ties a transcript to its
    job across sessions. Since Claude Code 2.1.352 the prompt can follow
    attachment lines and `isMeta` user lines: `job_usage` says which line is the prompt.
    Ids in the optional `former_ids` list count too, so a renamed job keeps its cost.
    """
    needles = [f"Job folder: {job_dir(i)}/" for i in [job["id"], *job.get("former_ids", [])]]
    prices = CONFIG["prices_usd_per_mtok"]
    total = 0.0
    tokens = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    for path in transcripts_dir().glob("*/subagents/agent-*.jsonl"):
        for model, c in job_usage(path, needles).values():
            if sum(c[k] for k in TOKEN_KEYS) == 0:
                continue
            if model not in prices:
                raise Refused(f"no price for model {model} in factory/config.json prices_usd_per_mtok")
            p = prices[model]
            write_5m = c["cache_creation_input_tokens"] - c["write_1h"]
            total += (c["input_tokens"] * p["input"]
                      + c["output_tokens"] * p["output"]
                      + write_5m * p["cache_write_5m"]
                      + c["write_1h"] * p["cache_write_1h"]
                      + c["cache_read_input_tokens"] * p["cache_read"]) / 1e6
            tokens["input"] += c["input_tokens"]
            tokens["output"] += c["output_tokens"]
            tokens["cache_write"] += c["cache_creation_input_tokens"]
            tokens["cache_read"] += c["cache_read_input_tokens"]
    return round(total, 2), tokens


def elapsed(job):
    start = datetime.fromisoformat(job["started"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(job["ended"].replace("Z", "+00:00")) if job["ended"] else datetime.now(timezone.utc)
    minutes = int((end - start).total_seconds() // 60)
    return f"{minutes // 60}h{minutes % 60:02d}m" if minutes >= 60 else f"{minutes}m"
