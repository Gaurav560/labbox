"""From a grid of runs to the numbers that matter: pass@1 (how often one run succeeds), pass@k (at least one of k runs
succeeds) and pass^k (all k runs succeed), each estimated per task from n runs with c successes, then averaged.

  python passk.py
"""
import json
from math import comb


def pass_at_k(n: int, c: int, k: int) -> float:
    # TODO (task pass_hat_k): pass@k: the chance that at least one of k runs passed, when k of the n runs are drawn.
    return 0.0


def pass_hat_k(n: int, c: int, k: int) -> float:
    # TODO (task pass_hat_k): pass^k: the chance that all k drawn runs passed.
    return 0.0


def summary(grid: dict[str, list[bool]]) -> dict:
    # TODO (task pass_hat_k): the three numbers of the lesson's table for the whole grid: each one computed per task, then averaged
    # TODO (task pass_hat_k): over the tasks.
    return {}


if __name__ == "__main__":
    result = summary(json.load(open("trials.json")))
    json.dump(result, open("passk.json", "w"), indent=1)
    print(json.dumps(result))
