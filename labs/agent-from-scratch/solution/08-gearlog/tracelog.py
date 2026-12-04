"""A trace of the last run: one JSON line per event in trace.jsonl. The agent records a "task" event, then one
"model" event per model call (the tools it asked for, its answer, tokens and milliseconds) and one "tool" event per
tool call (name, arguments, result, milliseconds).

  python tracelog.py      (sums up the last run)
"""
import json
import os
import time

PATH = os.environ.get("GEARLOG_TRACE", "trace.jsonl")


def start(task: str) -> None:
    """A new run: the trace starts again with the task."""
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(json.dumps({"t": round(time.time(), 3), "kind": "task", "task": task}) + "\n")


def read(path: str = PATH) -> list[dict]:
    return [json.loads(line) for line in open(path, encoding="utf-8")] if os.path.exists(path) else []


def record(event: dict) -> None:
    with open(PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": round(time.time(), 3), **event}) + "\n")


def summary(path: str = PATH) -> dict:
    events = read(path)
    models = [e for e in events if e["kind"] == "model"]
    tools_ = [e for e in events if e["kind"] == "tool"]
    return {"steps": len(models), "tool_calls": len(tools_),
            "errors": sum(1 for e in tools_ if "error" in json.loads(e["result"])),
            "tokens": sum(e["tokens"] for e in models), "ms": round(sum(e.get("ms", 0) for e in events))}


if __name__ == "__main__":
    print(summary())
