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
    if tpr + tnr <= 1:
        raise ValueError(f"TPR + TNR = {tpr + tnr:.3f}: the judge is no better than a coin, there is nothing to correct with")
    return min(1.0, max(0.0, (observed + tnr - 1) / (tpr + tnr - 1)))


def rates(labels, preds) -> tuple[float, float]:
    passes = [p for label, p in zip(labels, preds) if label == 1]
    fails = [p for label, p in zip(labels, preds) if label == 0]
    return sum(passes) / len(passes), sum(1 - p for p in fails) / len(fails)


def estimate(labels: list[int], preds: list[int], unlabeled: list[int]) -> dict:
    tpr, tnr = rates(labels, preds)
    observed = sum(unlabeled) / len(unlabeled)
    return {"observed": round(observed, 3), "tpr": round(tpr, 3), "tnr": round(tnr, 3), "corrected": round(corrected(observed, tpr, tnr), 3)}


def interval(labels: list[int], preds: list[int], unlabeled: list[int], iterations: int = 20000, seed: int = 13) -> list[float]:
    rng = np.random.default_rng(seed)
    labels, preds = np.asarray(labels), np.asarray(preds)
    observed, n, samples = sum(unlabeled) / len(unlabeled), len(labels), []
    for _ in range(iterations):
        pick = rng.integers(0, n, n)
        lab, pre = labels[pick], preds[pick]
        if lab.sum() == 0 or lab.sum() == n:
            continue
        tpr, tnr = rates(lab, pre)
        if tpr + tnr <= 1:
            continue
        samples.append(corrected(observed, tpr, tnr))
    return [round(float(np.percentile(samples, 2.5)), 3), round(float(np.percentile(samples, 97.5)), 3)]


if __name__ == "__main__":
    result = {}
    for name in JUDGES:
        labels, preds, unlabeled = load(name)
        result[name] = {**estimate(labels, preds, unlabeled), "interval": interval(labels, preds, unlabeled)}
    json.dump(result, open("corrected.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
