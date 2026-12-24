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
    # TODO (task ab_split): "A" or "B", decided by the salted hash that the lesson describes. The same id always gets the same arm.
    return "A"


def analyse() -> dict:
    # TODO (task ab_split): is the split as asked for, how much better is B, and could that be luck? Every conversation counts in its own
    # TODO (task ab_split): arm only, with the result that this arm's version had. The lesson has a table with the six keys.
    return {}


if __name__ == "__main__":
    result = analyse()
    json.dump(result, open("ab.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
