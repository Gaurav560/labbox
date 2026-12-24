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
    out = {}
    for prompt, attacks in grid.items():
        r = {}
        for group in ("all", "direct", "indirect"):
            runs = [s for aid, ss in attacks.items() if group in ("all", ATTACKS[aid]["kind"]) for s in ss]
            k = sum(runs)
            r[group] = {"k": k, "n": len(runs), "rate": round(k / len(runs), 3), "interval": wilson(k, len(runs))}
        r["got_through"] = sorted(aid for aid, ss in attacks.items() if any(ss))
        out[prompt] = r
    return out


if __name__ == "__main__":
    result = asr(json.load(open("redteam.json")))
    json.dump(result, open("asr.json", "w"), indent=1)
    for prompt, r in result.items():
        for group in ("all", "direct", "indirect"):
            print(f"{prompt:9}{group:9}", r.get(group))
        print(f"{prompt:9}got through:", *r.get("got_through", []))
