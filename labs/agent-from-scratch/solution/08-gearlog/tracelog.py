"""The trace: one JSON line per event in trace.jsonl. A run begins with a "task" event. Then comes one "model" event per
model call (the tools it asked for, its answer, tokens and milliseconds) and one "tool" event per tool call (name,
arguments, result, milliseconds). New lines go to the end of the file, so the runs of yesterday are still there.

  python tracelog.py      (sums up the last run)
"""
import json
import os
import time

PATH = os.environ.get("GEARLOG_TRACE", "trace.jsonl")


def start(task: str) -> None:
    """A new run begins: its first event is the task."""
    record({"kind": "task", "task": task})


def read(path: str | None = None) -> list[dict]:
    """The events of the last run: everything from the last "task" line on."""
    path = path or PATH
    events = [json.loads(line) for line in open(path, encoding="utf-8")] if os.path.exists(path) else []
    starts = [i for i, e in enumerate(events) if e["kind"] == "task"]
    return events[starts[-1]:] if starts else events


def record(event: dict) -> None:
    with open(PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": round(time.time(), 3), **event}) + "\n")


def summary(path: str | None = None) -> dict:
    events = read(path)
    models = [e for e in events if e["kind"] == "model"]
    tools_ = [e for e in events if e["kind"] == "tool"]
    return {"steps": len(models), "tool_calls": len(tools_),
            "errors": sum(1 for e in tools_ if "error" in json.loads(e["result"])),
            "tokens": sum(e["tokens"] for e in models), "ms": round(sum(e["ms"] for e in models + tools_))}


if __name__ == "__main__":
    print(summary())
