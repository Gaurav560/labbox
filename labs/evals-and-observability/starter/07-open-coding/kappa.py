"""How far do your labels agree with the expert's? Cohen's kappa over the conversations you labelled.

  python kappa.py
"""
import json

EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))


def kappa(pairs: list[tuple[str, str]]) -> dict:
    """pairs: (your label, the expert's label), each "pass" or "fail"."""
    # TODO (task kappa_with_expert): count the four cells ("pass/pass", "pass/fail", "fail/pass", "fail/fail": yours/the
    # TODO (task kappa_with_expert): expert's); observed agreement po = agreeing pairs / n; chance agreement pe = (your pass
    # TODO (task kappa_with_expert): share x the expert's pass share) + (your fail share x the expert's fail share);
    # TODO (task kappa_with_expert): kappa = (po - pe) / (1 - pe). Return {"n", "table", "agreement" (po), "kappa"},
    # TODO (task kappa_with_expert): the last two rounded to 3 places.
    return {}


if __name__ == "__main__":
    notes = [json.loads(line) for line in open("notes.jsonl")]
    result = kappa([(n["label"], EXPERT[n["conversation_id"]]["label"]) for n in notes])
    json.dump(result, open("kappa.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
