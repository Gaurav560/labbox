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
    # TODO (task step_trace): append the event to PATH as one line of JSON, with "t" (time.time() rounded to 3 places)
    # TODO (task step_trace): first.
    pass


def summary(path: str = PATH) -> dict:
    # TODO (task step_trace): from read(path): {"steps": the number of "model" events, "tool_calls": the number of "tool"
    # TODO (task step_trace): events, "errors": tool events whose result (JSON text) has an "error", "tokens": the sum of
    # TODO (task step_trace): the model events' tokens, "ms": the sum of every event's ms, rounded}.
    return {}


if __name__ == "__main__":
    print(summary())
