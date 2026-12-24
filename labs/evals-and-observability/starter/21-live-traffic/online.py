"""Online evaluation: after a release, the reference judge (chapter 13) reads a sample of the live answers. Here it has read all
1,000 answers of a week, so you can see how close a sample gets.

  python online.py
"""
import hashlib
import json
import math

TPR, TNR = 1.0, 0.956  # the reference judge on the 90 labelled test answers (chapter 13)
VERDICTS = {v["id"]: v["verdict"] for v in map(json.loads, open("/opt/ledgerline/judges/reference_judge_on_production.jsonl"))}
Z = 1.96


def wilson(k: int, n: int) -> list[float]:
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z / (1 + Z * Z / n) * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return [centre - half, centre + half]


def corrected(observed: float) -> float:
    """Rogan-Gladen (chapter 13): the true pass rate behind an observed judge pass rate."""
    return min(1.0, max(0.0, (observed + TNR - 1) / (TPR + TNR - 1)))


def in_sample(answer_id: str, percent: int) -> bool:
    # TODO (task online_judge): does this answer belong to the sample of `percent` percent? The hash of its id decides, so the same id
    # TODO (task online_judge): is always in or always out. The lesson has the exact rule.
    return False


def estimate(percent: int) -> dict:
    # TODO (task online_judge): how many answers are in the sample, which share of them did the judge pass, and what is the pass rate
    # TODO (task online_judge): behind that, with its interval? The lesson names the four keys. wilson() and corrected() do the arithmetic.
    return {}


if __name__ == "__main__":
    result = {str(p): estimate(p) for p in (5, 20, 100)}
    json.dump(result, open("online.json", "w"), indent=1)
    for p, e in result.items():
        print(f"{p:>3}%", e)
