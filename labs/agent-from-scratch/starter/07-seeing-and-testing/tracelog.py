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
    # TODO (task step_trace): this drops the event. Add it to the end of the trace as one line of JSON, together with the
    # TODO (task step_trace): time, "t". Everything that is already in the file must stay.
    pass


def summary(path: str | None = None) -> dict:
    # TODO (task step_trace): this sums up nothing. Take the events of the last run and return the five numbers from the
    # TODO (task step_trace): lesson's table: steps, tool_calls, errors, tokens and ms.
    return {}


if __name__ == "__main__":
    print(summary())
