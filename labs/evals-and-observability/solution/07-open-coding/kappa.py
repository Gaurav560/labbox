"""How far do your labels agree with the expert's? Cohen's kappa over the conversations you labelled.

  python kappa.py
"""
import json

EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))


def kappa(pairs: list[tuple[str, str]]) -> dict:
    """pairs: (your label, the expert's label), each "pass" or "fail"."""
    n = len(pairs)
    table = {f"{a}/{b}": sum(1 for x, y in pairs if (x, y) == (a, b)) for a in ("pass", "fail") for b in ("pass", "fail")}
    po = (table["pass/pass"] + table["fail/fail"]) / n
    you_pass = (table["pass/pass"] + table["pass/fail"]) / n
    expert_pass = (table["pass/pass"] + table["fail/pass"]) / n
    pe = you_pass * expert_pass + (1 - you_pass) * (1 - expert_pass)
    return {"n": n, "table": table, "agreement": round(po, 3), "kappa": round((po - pe) / (1 - pe), 3)}


if __name__ == "__main__":
    notes = [json.loads(line) for line in open("notes.jsonl")]
    result = kappa([(n["label"], EXPERT[n["conversation_id"]]["label"]) for n in notes])
    json.dump(result, open("kappa.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
