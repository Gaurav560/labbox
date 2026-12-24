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
    # TODO (task slowest_turns): how long did each trader message take, which were the slowest 5%, and did those make more
    # TODO (task slowest_turns): model calls than the rest? Return the keys of the lesson's table, and write them to
    # TODO (task slowest_turns): latency.json.
    return {}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_traces.jsonl"), indent=1))
