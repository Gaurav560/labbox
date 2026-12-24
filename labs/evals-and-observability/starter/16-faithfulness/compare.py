"""Faithfulness against correctness: where do Ragas's score and the expert's label disagree?

  python compare.py
"""
import json

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/faithfulness/items.json"))}
FAITHFUL, UNFAITHFUL = 0.9, 0.6


def disagreements(scores: dict[str, float]) -> dict:
    # TODO (task faithful_but_wrong): two sorted lists of ids, under the names that the lesson gives: where the score is high
    # TODO (task faithful_but_wrong): and the expert says fail, and where the score is low and the expert says pass.
    return {}


if __name__ == "__main__":
    result = disagreements(json.load(open("faithfulness.json")))
    json.dump(result, open("compare.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
