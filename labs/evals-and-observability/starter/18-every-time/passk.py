"""From a grid of runs to the numbers that matter: pass@1 (how often one run succeeds), pass@k (at least one of k runs
succeeds) and pass^k (all k runs succeed), each estimated per task from n runs with c successes, then averaged.

  python passk.py
"""
import json
from math import comb


def pass_at_k(n: int, c: int, k: int) -> float:
    # TODO (task pass_hat_k): the chance that at least one of k runs, drawn from the n without replacement, passed:
    # TODO (task pass_hat_k): 1 - comb(n - c, k) / comb(n, k).
    return 0.0


def pass_hat_k(n: int, c: int, k: int) -> float:
    # TODO (task pass_hat_k): the chance that all k drawn runs passed: comb(c, k) / comb(n, k).
    return 0.0


def summary(grid: dict[str, list[bool]]) -> dict:
    # TODO (task pass_hat_k): over the tasks of grid (n runs each, c of them passed): {"pass@1": the mean of c / n,
    # TODO (task pass_hat_k): "pass@5": the mean of pass_at_k(n, c, 5), "pass^k": [the mean of pass_hat_k(n, c, k) for
    # TODO (task pass_hat_k): k = 1 to 5]}, every number rounded to 3 places.
    return {}


if __name__ == "__main__":
    result = summary(json.load(open("trials.json")))
    json.dump(result, open("passk.json", "w"), indent=1)
    print(json.dumps(result))
