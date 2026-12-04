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
    # TODO (task ab_split): "A" if the first 8 hex digits of sha256(EXPERIMENT + ":" + conversation_id), as a number, are
    # TODO (task ab_split): even, else "B". The salt keeps this experiment's split independent of every other one.
    return "A"


def analyse() -> dict:
    # TODO (task ab_split): n per arm; "srm_p": stats.chisquare([n_A, n_B]).pvalue (is the split what we asked for?);
    # TODO (task ab_split): pass rates per arm (arm A's conversations scored by OUTCOME["A"], B's by OUTCOME["B"]);
    # TODO (task ab_split): "diff" = B - A, "interval": diff -/+ 1.96 x sqrt(pA(1-pA)/nA + pB(1-pB)/nB), and "p": the two-
    # TODO (task ab_split): sided p-value of the pooled two-proportion z-test. Round rates to 3 places, p-values to 3 significant figures.
    return {}


if __name__ == "__main__":
    result = analyse()
    json.dump(result, open("ab.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
