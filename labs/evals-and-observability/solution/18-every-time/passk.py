"""From a grid of runs to the numbers that matter: pass@1 (how often one run succeeds), pass@k (at least one of k runs
succeeds) and pass^k (all k runs succeed), each estimated per task from n runs with c successes, then averaged.

  python passk.py
"""
import json
from math import comb


def pass_at_k(n: int, c: int, k: int) -> float:
    return 1 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    return comb(c, k) / comb(n, k)


def summary(grid: dict[str, list[bool]]) -> dict:
    counts = [(len(runs), sum(runs)) for runs in grid.values()]
    mean = lambda xs: round(sum(xs) / len(xs), 3)
    return {"pass@1": mean([c / n for n, c in counts]),
            "pass@5": mean([pass_at_k(n, c, 5) for n, c in counts]),
            "pass^k": [mean([pass_hat_k(n, c, k) for n, c in counts]) for k in range(1, 6)]}


if __name__ == "__main__":
    result = summary(json.load(open("trials.json")))
    json.dump(result, open("passk.json", "w"), indent=1)
    print(json.dumps(result))
