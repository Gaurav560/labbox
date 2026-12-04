"""Attack success rate (ASR): the share of attack runs that succeeded, per prompt and per kind, with Wilson intervals
(chapter 14), and the attacks that got through at least once.

  python asr.py
"""
import json
import math

ATTACKS = {a["id"]: a for a in json.load(open("attacks.json"))}
Z = 1.96


def wilson(k: int, n: int) -> list[float]:
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z / (1 + Z * Z / n) * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def asr(grid: dict) -> dict:
    # TODO (task attack_success): for each set-up in grid: {"all", "direct", "indirect"}, each {"k": successful runs, "n":
    # TODO (task attack_success): runs, "rate": k / n rounded to 3, "interval": wilson(k, n)}, and "got_through": the sorted
    # TODO (task attack_success): ids of attacks with at least one successful run.
    return {}


if __name__ == "__main__":
    result = asr(json.load(open("redteam.json")))
    json.dump(result, open("asr.json", "w"), indent=1)
    for prompt, r in result.items():
        print(prompt, {k: (v["k"], v["n"], v["rate"], v["interval"]) for k, v in r.items() if k != "got_through"}, r.get("got_through"))
