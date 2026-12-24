"""How far do your labels agree with the expert's? Cohen's kappa over the conversations you labelled.

  python kappa.py
"""
import json

EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))


def kappa(pairs: list[tuple[str, str]]) -> dict:
    """pairs: (your label, the expert's label), each "pass" or "fail"."""
    # TODO (task kappa_with_expert): how many pairs there are ("n"), the four counts ("table"), the share of pairs that agree
    # TODO (task kappa_with_expert): ("agreement") and Cohen's kappa ("kappa"), the last two rounded to 3 places.
    return {}


if __name__ == "__main__":
    notes = [json.loads(line) for line in open("notes.jsonl")]
    result = kappa([(n["label"], EXPERT[n["conversation_id"]]["label"]) for n in notes])
    json.dump(result, open("kappa.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
