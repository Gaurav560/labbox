"""Berthdesk's trace: one JSON line per event, so you can see afterwards what the agent read and what it did.
The file is trace.jsonl in this folder (or the path in the BERTHDESK_TRACE environment variable)."""
import json
import os


def path():
    return os.environ.get("BERTHDESK_TRACE", "trace.jsonl")


def record(event):
    """Appends one event (a dict) to the trace file as one line of JSON."""
    with open(path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")


def read():
    """Every event in the trace, oldest first."""
    if not os.path.exists(path()):
        return []
    with open(path(), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
