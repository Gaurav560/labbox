"""Is v2 better than v1? A paired comparison: the same 300 conversations, answered by both prompts.

  python paired.py
"""
import json
import math

from scipy import stats

from intervals import Z, results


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


if __name__ == "__main__":
    result = compare(results("v1"), results("v2"))
    json.dump(result, open("paired.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
