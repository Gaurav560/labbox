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
    # TODO (task slowest_turns): from the "invoke_agent ledgerline" spans (one per turn), write latency.json with
    # TODO (task slowest_turns): "p50_ms" and "p95_ms" of their duration_ms (rounded to 1 place), "slowest" (the trace ids of
    # TODO (task slowest_turns): the slowest 5% of turns, math.ceil(5% of the turns), slowest first), and "chat_calls": the
    # TODO (task slowest_turns): mean number of chat spans per turn in the slowest 5% and in all the others
    # TODO (task slowest_turns): ({"slowest": ..., "others": ...}, rounded to 2 places).
    return {}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_traces.jsonl"), indent=1))
