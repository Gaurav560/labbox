"""Pass rates with error bars: Ledgerline's two system prompts (v1, v2) over the 300 recorded conversations, graded by
chapter 10's code checks (a conversation passes when no check flags it).

  python intervals.py
"""
import json
import math

from scipy import stats

import grade

Z = 1.96  # 95%


def results(version: str) -> dict[str, tuple[bool, str]]:
    """conversation id -> (passed every code check, its category)."""
    rows = [json.loads(line) for line in open(f"/opt/ledgerline/datasets/{version}.jsonl")]
    return {r["conversation_id"]: (not any(check(r) for check in grade.CHECKS.values()), r["category"]) for r in rows}


def wilson(k: int, n: int) -> list[float]:
    # TODO (task wilson_intervals): the Wilson score interval for k passes out of n, as [low, high], rounded to 3 places.
    return []


def beta(k: int, n: int) -> list[float]:
    # TODO (task wilson_intervals): the Beta interval for k passes out of n, as [low, high], rounded to 3 places.
    return []


def clustered_se(passed: list[bool], clusters: list[str]) -> float:
    # TODO (task wilson_intervals): Miller's clustered standard error. passed[i] says whether conversation i passed, clusters[i]
    # TODO (task wilson_intervals): which group it belongs to. The lesson's six conversations are the test case.
    return 0.0


def summary(version: str) -> dict:
    # TODO (task wilson_intervals): grade this version's conversations with results(), and return the seven numbers of the
    # TODO (task wilson_intervals): lesson's table.
    return {}


if __name__ == "__main__":
    result = {v: summary(v) for v in ("v1", "v2")}
    json.dump(result, open("intervals.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
