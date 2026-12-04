"""An A/B test on the week: each conversation goes to arm A (v1, the old release) or arm B (v2 with the idempotent invoice
tool) by a salted hash of its id, as a live split would send it. Both versions really answered every conversation, so the
outcome in each arm is real: did it pass every code check?

  python ab.py
"""
import hashlib
import json
import math

from scipy import stats

import grade

EXPERIMENT = "prompt-v2-fixed"
RUNS = {"A": "/opt/ledgerline/datasets/v1.jsonl", "B": "/opt/ledgerline/datasets/v2_fixed.jsonl"}
OUTCOME = {arm: {r["conversation_id"]: not any(check(r) for check in grade.CHECKS.values())
                 for r in map(json.loads, open(path))} for arm, path in RUNS.items()}


def arm(conversation_id: str) -> str:
    return "A" if int(hashlib.sha256(f"{EXPERIMENT}:{conversation_id}".encode()).hexdigest()[:8], 16) % 2 == 0 else "B"


def analyse() -> dict:
    groups = {"A": [], "B": []}
    for cid in OUTCOME["A"]:
        a = arm(cid)
        groups[a].append(OUTCOME[a][cid])
    n_a, n_b = len(groups["A"]), len(groups["B"])
    p_a, p_b = sum(groups["A"]) / n_a, sum(groups["B"]) / n_b
    diff = p_b - p_a
    se = math.sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    pooled = (sum(groups["A"]) + sum(groups["B"])) / (n_a + n_b)
    z = diff / math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    sig = lambda x: float(f"{x:.3g}")
    return {"n": {"A": n_a, "B": n_b}, "srm_p": sig(stats.chisquare([n_a, n_b]).pvalue),
            "pass_rate": {"A": round(p_a, 3), "B": round(p_b, 3)}, "diff": round(diff, 3),
            "interval": [round(diff - 1.96 * se, 3), round(diff + 1.96 * se, 3)], "p": sig(2 * stats.norm.sf(abs(z)))}


if __name__ == "__main__":
    result = analyse()
    json.dump(result, open("ab.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
