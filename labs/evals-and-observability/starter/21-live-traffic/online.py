"""Online evaluation: after release, the reference judge (chapter 12) reads a sample of live answers. Here it has read all
1,000 answers of the first week, so you can see how close a sample gets.

  python online.py
"""
import hashlib
import json
import math

TPR, TNR = 1.0, 0.956  # the reference judge on the 90 labelled test answers (chapters 12 and 13)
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
    # TODO (task online_judge): hash sampling: the first 8 hex digits of sha256(answer_id) as a number, modulo 100, below
    # TODO (task online_judge): percent. The same id is always in or out, on every machine and every rerun.
    return False


def estimate(percent: int) -> dict:
    # TODO (task online_judge): the ids in the sample; k = the judge's passes among them; {"sampled": n, "raw": k / n,
    # TODO (task online_judge): "corrected": corrected(k / n), "interval": wilson(k, n) with corrected() applied to both
    # TODO (task online_judge): ends}, every number rounded to 3 places.
    return {}


if __name__ == "__main__":
    result = {str(p): estimate(p) for p in (5, 20, 100)}
    json.dump(result, open("online.json", "w"), indent=1)
    for p, e in result.items():
        print(f"{p:>3}%", e)
