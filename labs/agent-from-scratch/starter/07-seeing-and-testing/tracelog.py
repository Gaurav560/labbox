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
    # TODO (task step_trace): this drops the event. Add it to the end of the trace as one line of JSON, together with the
    # TODO (task step_trace): time, "t", as start() does.
    pass


def summary(path: str = PATH) -> dict:
    # TODO (task step_trace): this sums up nothing. Read the trace back and return the five numbers from the lesson's
    # TODO (task step_trace): table: steps, tool_calls, errors, tokens and ms.
    return {}


if __name__ == "__main__":
    print(summary())
