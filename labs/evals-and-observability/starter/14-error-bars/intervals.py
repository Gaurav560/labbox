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
    # TODO (task wilson_intervals): the Wilson score interval for k passes out of n:
    # TODO (task wilson_intervals): centre = (p + Z^2 / 2n) / (1 + Z^2 / n), half = Z / (1 + Z^2 / n) * sqrt(p(1 - p) / n + Z^2 / 4n^2).
    return []


def beta(k: int, n: int) -> list[float]:
    # TODO (task wilson_intervals): the 2.5% and 97.5% points of Beta(1 + k, 1 + n - k): stats.beta.ppf(q, a, b).
    return []


def clustered_se(passed: list[bool], clusters: list[str]) -> float:
    # TODO (task wilson_intervals): Miller's clustered standard error: with p the overall rate and n the count, add up, per
    # TODO (task wilson_intervals): cluster, (sum of (x - p) over its members) squared; se = sqrt(that sum) / n.
    return 0.0


def summary(version: str) -> dict:
    # TODO (task wilson_intervals): {"n", "passed", "rate", "wilson", "beta" (both rounded to 3), "se_naive" (sqrt(p(1-p)/n)),
    # TODO (task wilson_intervals): "se_clustered" (clustered by category), both rounded to 4}.
    return {}


if __name__ == "__main__":
    result = {v: summary(v) for v in ("v1", "v2")}
    json.dump(result, open("intervals.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
