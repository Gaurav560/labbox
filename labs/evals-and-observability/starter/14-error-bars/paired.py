"""Is v2 better than v1? A paired comparison: the same 300 conversations, answered by both prompts.

  python paired.py
"""
import json
import math

from scipy import stats

from intervals import Z, results


def compare(a: dict, b: dict) -> dict:
    """a, b: conversation id -> (passed, category), for v1 and v2."""
    # TODO (task paired_comparison): compare the two versions conversation by conversation, over the ids that both have, and
    # TODO (task paired_comparison): return the seven numbers of the lesson's table. Everything follows from one list: v2 minus
    # TODO (task paired_comparison): v1 for every conversation, which is 1, 0 or -1.
    return {}


if __name__ == "__main__":
    result = compare(results("v1"), results("v2"))
    json.dump(result, open("paired.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
