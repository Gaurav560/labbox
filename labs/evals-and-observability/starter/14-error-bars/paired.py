"""Is v2 better than v1? A paired comparison: the same 300 conversations, answered by both prompts.

  python paired.py
"""
import json
import math

from scipy import stats

from intervals import Z, results


def compare(a: dict, b: dict) -> dict:
    """a, b: conversation id -> (passed, category), for v1 and v2."""
    # TODO (task paired_comparison): over the ids both have: only_v1 (v1 passed, v2 failed) and only_v2 (the reverse);
    # TODO (task paired_comparison): difference = v2's rate minus v1's; the paired standard error = the standard deviation of
    # TODO (task paired_comparison): the per-conversation differences (v2 minus v1, as 1, 0 or -1; divide by n) over sqrt(n);
    # TODO (task paired_comparison): McNemar's exact p-value = stats.binomtest(only_v2, only_v1 + only_v2, 0.5).pvalue; and
    # TODO (task paired_comparison): items_for_3_points = ceil((Z + 0.84)^2 x variance of the differences / 0.03^2) (80% power).
    # TODO (task paired_comparison): Return {"n", "only_v1", "only_v2", "difference" (3), "se_paired" (4), "mcnemar_p" (3 significant figures),
    # TODO (task paired_comparison): "items_for_3_points"}.
    return {}


if __name__ == "__main__":
    result = compare(results("v1"), results("v2"))
    json.dump(result, open("paired.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
