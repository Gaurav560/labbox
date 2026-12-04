"""Faithfulness against correctness: where do Ragas's score and the expert's label disagree?

  python compare.py
"""
import json

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/faithfulness/items.json"))}
FAITHFUL, UNFAITHFUL = 0.9, 0.6


def disagreements(scores: dict[str, float]) -> dict:
    # TODO (task faithful_but_wrong): {"faithful_but_wrong": ids scored at least FAITHFUL that the expert failed,
    # TODO (task faithful_but_wrong): "correct_but_unfaithful": ids scored below UNFAITHFUL that the expert passed}, sorted.
    return {}


if __name__ == "__main__":
    result = disagreements(json.load(open("faithfulness.json")))
    json.dump(result, open("compare.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
