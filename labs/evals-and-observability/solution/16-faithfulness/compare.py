"""Faithfulness against correctness: where do Ragas's score and the expert's label disagree?

  python compare.py
"""
import json

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/faithfulness/items.json"))}
FAITHFUL, UNFAITHFUL = 0.9, 0.6


def disagreements(scores: dict[str, float]) -> dict:
    return {"faithful_but_wrong": sorted(i for i, s in scores.items() if s >= FAITHFUL and ITEMS[i]["expert"] == "fail"),
            "correct_but_unfaithful": sorted(i for i, s in scores.items() if s < UNFAITHFUL and ITEMS[i]["expert"] == "pass")}


if __name__ == "__main__":
    result = disagreements(json.load(open("faithfulness.json")))
    json.dump(result, open("compare.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
