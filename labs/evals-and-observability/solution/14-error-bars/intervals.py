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
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z / (1 + Z * Z / n) * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return [round(centre - half, 3), round(centre + half, 3)]


def beta(k: int, n: int) -> list[float]:
    return [round(float(stats.beta.ppf(q, 1 + k, 1 + n - k)), 3) for q in (0.025, 0.975)]


def clustered_se(passed: list[bool], clusters: list[str]) -> float:
    n, p = len(passed), sum(passed) / len(passed)
    sums: dict[str, float] = {}
    for x, c in zip(passed, clusters):
        sums[c] = sums.get(c, 0.0) + (x - p)
    return math.sqrt(sum(s * s for s in sums.values())) / n


def summary(version: str) -> dict:
    res = results(version)
    passed = [ok for ok, _ in res.values()]
    clusters = [c for _, c in res.values()]
    n, k = len(passed), sum(passed)
    p = k / n
    return {"n": n, "passed": k, "rate": round(p, 3), "wilson": wilson(k, n), "beta": beta(k, n),
            "se_naive": round(math.sqrt(p * (1 - p) / n), 4), "se_clustered": round(clustered_se(passed, clusters), 4)}


if __name__ == "__main__":
    result = {v: summary(v) for v in ("v1", "v2")}
    json.dump(result, open("intervals.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
