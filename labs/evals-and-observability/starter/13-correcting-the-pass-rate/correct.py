"""What share of Ledgerline's production answers really pass? Each judge's raw pass rate on 1,000 production answers,
corrected for its own errors, measured on the labelled test split (pass = 1, fail = 0).

  python correct.py
"""
import json

import numpy as np

J = "/opt/ledgerline/judges/"
ITEMS = {i["id"]: i for i in json.load(open(J + "judge_set.json"))}
TEST = sorted(i for i, x in ITEMS.items() if x["split"] == "test")
JUDGES = {"first": ("first_judge_on_judge_set.jsonl", "first_judge_on_production.jsonl"),
          "reference": ("reference_judge_on_judge_set.jsonl", "reference_judge_on_production.jsonl")}


def load(name: str) -> tuple[list[int], list[int], list[int]]:
    """(human labels on test, the judge's verdicts on test, its verdicts on production), as 1 for pass and 0 otherwise."""
    labelled, production = JUDGES[name]
    verdicts = {v["id"]: v["verdict"] for v in map(json.loads, open(J + labelled))}
    labels = [int(ITEMS[i]["human"] == "pass") for i in TEST]
    preds = [int(verdicts[i] == "pass") for i in TEST]
    unlabeled = [int(v["verdict"] == "pass") for v in map(json.loads, open(J + production))]
    return labels, preds, unlabeled


def corrected(observed: float, tpr: float, tnr: float) -> float:
    # TODO (task rogan_gladen): the Rogan-Gladen estimate of the true pass rate. It never leaves 0..1, and a judge that is no
    # TODO (task rogan_gladen): better than a coin cannot be corrected: refuse it with a ValueError.
    return observed


def estimate(labels: list[int], preds: list[int], unlabeled: list[int]) -> dict:
    # TODO (task rogan_gladen): measure the judge on the labelled answers, take its pass rate on production, and correct it.
    # TODO (task rogan_gladen): Return the four numbers of the lesson's table. Round only what you return.
    return {}


def interval(labels: list[int], preds: list[int], unlabeled: list[int], iterations: int = 20000, seed: int = 13) -> list[float]:
    # TODO (task bootstrap_interval): resample the labelled answers as the worked example does, correct the same observed rate
    # TODO (task bootstrap_interval): with the rates of each sample, and return the two ends of the middle 95%, rounded to 3
    # TODO (task bootstrap_interval): places. A sample that cannot be corrected is left out.
    return []


if __name__ == "__main__":
    result = {}
    for name in JUDGES:
        labels, preds, unlabeled = load(name)
        result[name] = {**estimate(labels, preds, unlabeled), "interval": interval(labels, preds, unlabeled)}
    json.dump(result, open("corrected.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
