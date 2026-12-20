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


def prompt_text(line):
    content = json.loads(line)["message"]["content"]
    if isinstance(content, str):
        return content
    return " ".join(b.get("text", "") for b in content if isinstance(b, dict))


def cost_usd(job):
    """API-equivalent cost of every subagent whose prompt names this job's folder.

    Claude Code writes each subagent's messages, with model and token usage, to
    <config>/projects/<project>/<session>/subagents/agent-<id>.jsonl. Every
    factory prompt starts with `Job folder: <path>`, which ties a transcript to
    its job across sessions. Ids in the optional `former_ids` list count too,
    so a renamed job keeps its cost.
    """
    needles = [f"Job folder: {job_dir(i)}/" for i in [job["id"], *job.get("former_ids", [])]]
    prices = CONFIG["prices_usd_per_mtok"]
    total = 0.0
    for path in transcripts_dir().glob("*/subagents/agent-*.jsonl"):
        with path.open() as f:
            first = f.readline()
            if not first or not any(n in prompt_text(first) for n in needles):
                continue
            usage_by_message = {}
            for line in f:
                entry = json.loads(line)
                msg = entry.get("message")
                if entry.get("type") == "assistant" and isinstance(msg, dict) and msg.get("usage"):
                    usage_by_message[msg["id"]] = (msg["model"], msg["usage"])
        for model, u in usage_by_message.values():
            tokens = (u.get("input_tokens", 0) + u.get("output_tokens", 0)
                      + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0))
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
