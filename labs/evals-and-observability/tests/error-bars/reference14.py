"""The reference statistics for chapter 14 (the solution), to compare the learner's files with."""
import json
import math

from scipy import stats

import reference10 as grade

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


def compare(a: dict, b: dict) -> dict:
    """a, b: conversation id -> (passed, category), for v1 and v2."""
    ids = sorted(set(a) & set(b))
    diffs = [int(b[i][0]) - int(a[i][0]) for i in ids]
    n = len(ids)
    mean = sum(diffs) / n
    var = sum((d - mean) ** 2 for d in diffs) / n
    only_v1, only_v2 = diffs.count(-1), diffs.count(1)
    return {"n": n, "only_v1": only_v1, "only_v2": only_v2, "difference": round(mean, 3),
            "se_paired": round(math.sqrt(var / n), 4),
            "mcnemar_p": float(f"{stats.binomtest(only_v2, only_v1 + only_v2, 0.5).pvalue:.3g}"),
            "items_for_3_points": math.ceil((Z + 0.84) ** 2 * var / 0.03 ** 2)}


