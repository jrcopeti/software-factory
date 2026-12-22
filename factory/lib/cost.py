"""A job's cost, from the Claude Code transcripts, and its elapsed time."""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from lib.config import CONFIG, REPO
from lib.store import job_dir
from lib.tools import die


def transcripts_dir():
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO))


TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def entries(f):
    """The JSON objects of a transcript, one per line, passing over any line that is not one."""
    for line in f:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            yield entry


def prompt_text(entry):
    """The text of a user line, or None when its message has no string or list content."""
    msg = entry.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b["text"] for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return None


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool)


def reply_usage(entry):
    """(id, model, usage) of an assistant line, or None when the line lacks one of them or a token count is odd."""
    msg = entry.get("message")
    if not isinstance(msg, dict):
        return None
    usage, msg_id, model = msg.get("usage"), msg.get("id"), msg.get("model")
    if not (usage and isinstance(usage, dict) and isinstance(msg_id, str) and isinstance(model, str)):
        return None
    split = usage.get("cache_creation") or {}
    if (not all(is_count(usage.get(k, 0)) for k in TOKEN_KEYS) or not isinstance(split, dict)
            or not is_count(split.get("ephemeral_1h_input_tokens", 0))):
        return None
    return msg_id, model, usage


def job_usage(path, needles):
    """The usage of each reply in one transcript, by message id, or {} when it is not one of the job's.

    A transcript is the job's when a user line before the first assistant line names one of the needles.
    Lines before the prompt (attachments, `isMeta` reminders) and lines that can't be read are passed over.
    """
    matched = False
    usage_by_message = {}
    try:
        with path.open(encoding="utf-8", errors="replace") as f:
            for entry in entries(f):
                kind = entry.get("type")
                if kind == "assistant":
                    if not matched:
                        return {}
                    reply = reply_usage(entry)
                    if reply:
                        usage_by_message[reply[0]] = reply[1:]
                elif kind == "user" and not matched:
                    text = prompt_text(entry)
                    matched = text is not None and any(n in text for n in needles)
    except OSError:
        return {}
    return usage_by_message


def cost_usd(job):
    """API-equivalent cost of every subagent whose prompt names this job's folder.

    Claude Code writes each subagent's messages, with model and token usage, to
    <config>/projects/<project>/<session>/subagents/agent-<id>.jsonl. Every
    factory prompt starts with `Job folder: <path>`, which ties a transcript to
    its job across sessions. Since Claude Code 2.1.352 the prompt can follow
    attachment lines and `isMeta` user lines, so every user line before the
    first reply is searched. Ids in the optional `former_ids` list count too,
    so a renamed job keeps its cost.
    """
    needles = [f"Job folder: {job_dir(i)}/" for i in [job["id"], *job.get("former_ids", [])]]
    prices = CONFIG["prices_usd_per_mtok"]
    total = 0.0
    for path in transcripts_dir().glob("*/subagents/agent-*.jsonl"):
        for model, u in job_usage(path, needles).values():
            tokens = sum(u.get(k, 0) for k in TOKEN_KEYS)
            if tokens == 0:
                continue
            if model not in prices:
                die(f"no price for model {model} in factory/config.json prices_usd_per_mtok")
            p = prices[model]
            split = u.get("cache_creation") or {}
            write_1h = split.get("ephemeral_1h_input_tokens", 0)
            write_5m = u.get("cache_creation_input_tokens", 0) - write_1h
            total += (u.get("input_tokens", 0) * p["input"]
                      + u.get("output_tokens", 0) * p["output"]
                      + write_5m * p["cache_write_5m"]
                      + write_1h * p["cache_write_1h"]
                      + u.get("cache_read_input_tokens", 0) * p["cache_read"]) / 1e6
    return round(total, 2)


def elapsed(job):
    start = datetime.fromisoformat(job["started"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(job["ended"].replace("Z", "+00:00")) if job["ended"] else datetime.now(timezone.utc)
    minutes = int((end - start).total_seconds() // 60)
    return f"{minutes // 60}h{minutes % 60:02d}m" if minutes >= 60 else f"{minutes}m"
