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
    # TODO (task rogan_gladen): the Rogan-Gladen correction: (observed + tnr - 1) / (tpr + tnr - 1), clipped to 0..1. Raise
    # TODO (task rogan_gladen): ValueError when tpr + tnr <= 1 (the judge is no better than a coin: nothing to correct with).
    return observed


def estimate(labels: list[int], preds: list[int], unlabeled: list[int]) -> dict:
    # TODO (task rogan_gladen): tpr and tnr from the labelled test answers (pass = 1), the observed pass rate on production,
    # TODO (task rogan_gladen): and the corrected rate: {"observed", "tpr", "tnr", "corrected"}, each rounded to 3 places.
    return {}


def interval(labels: list[int], preds: list[int], unlabeled: list[int], iterations: int = 20000, seed: int = 13) -> list[float]:
    # TODO (task bootstrap_interval): resample the labelled test answers with replacement (np.random.default_rng(seed),
    # TODO (task bootstrap_interval): rng.integers(0, n, n) each time), recompute tpr and tnr, skip samples with no pass,
    # TODO (task bootstrap_interval): no fail or tpr + tnr <= 1, correct the same observed rate; return the 2.5th and 97.5th
    # TODO (task bootstrap_interval): percentiles, rounded to 3 places.
    return []


if __name__ == "__main__":
    result = {}
    for name in JUDGES:
        labels, preds, unlabeled = load(name)
        result[name] = {**estimate(labels, preds, unlabeled), "interval": interval(labels, preds, unlabeled)}
    json.dump(result, open("corrected.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
