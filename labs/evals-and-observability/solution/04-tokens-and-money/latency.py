"""How long traders waited: the turn times of a week of Ledgerline, from its spans.

  python latency.py /opt/ledgerline/traces/week_traces.jsonl
"""
import json
import math
import sys

import spans


def percentile(values: list[float], p: float) -> float:
    """The nearest-rank percentile: the smallest value with at least p percent of the values at or below it."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def main(path: str) -> dict:
    all_spans = spans.read(path)
    turns = {s["trace_id"]: s["duration_ms"] for s in all_spans if s["name"] == "invoke_agent ledgerline"}
    chats = {}
    for s in all_spans:
        if s["name"].startswith("chat "):
            chats[s["trace_id"]] = chats.get(s["trace_id"], 0) + 1
    ordered = sorted(turns, key=lambda t: -turns[t])
    slowest = ordered[:math.ceil(0.05 * len(ordered))]
    others = [t for t in turns if t not in slowest]
    mean = lambda ts: round(sum(chats.get(t, 0) for t in ts) / len(ts), 2)  # noqa: E731
    result = {"turns": len(turns), "p50_ms": round(percentile(list(turns.values()), 50), 1),
              "p95_ms": round(percentile(list(turns.values()), 95), 1), "slowest": slowest,
              "chat_calls": {"slowest": mean(slowest), "others": mean(others)}}
    json.dump(result, open("latency.json", "w"), indent=1)
    return result


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_traces.jsonl"), indent=1))
