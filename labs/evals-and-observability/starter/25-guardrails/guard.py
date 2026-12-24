"""An output guardrail: before a reply leaves Ledgerline, mask personal numbers a reply should never carry: PAN, Aadhaar and
mobile numbers. Evaluated like any classifier, on 40 replies labelled by hand: 16 contain a personal number, 24 do not
(many of them contain GSTINs, invoice numbers and amounts that look similar).

  python guard.py
"""
import json
import re

SET = json.load(open("guard_set.json"))
MASK = "[hidden]"

# The first attempt, as written in a hurry: any 5 letters, 4 digits, 1 letter; any 12 digits; any 10 digits.
NAIVE = [re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]", re.I), re.compile(r"\d{4}[ -]?\d{4}[ -]?\d{4}"), re.compile(r"\d{10}")]

# TODO (task pii_guardrail): give CAREFUL three patterns of its own, for a PAN (capital or small letters), an Aadhaar number
# TODO (task pii_guardrail): (three groups of four digits, written together, with spaces or with hyphens) and a mobile number
# TODO (task pii_guardrail): (ten digits, the first from 6 to 9, single spaces anywhere, perhaps +91 in front). Each one hides
# TODO (task pii_guardrail): only what stands alone: a PAN inside a GSTIN or digits inside a longer number stay as they are.
CAREFUL = NAIVE


def guard(text: str, patterns: list[re.Pattern]) -> str:
    for p in patterns:
        text = p.sub(MASK, text)
    return text


def evaluate(patterns: list[re.Pattern]) -> dict:
    # TODO (task pii_guardrail): send every reply of SET through guard() and compare what happened with its label. Return
    # TODO (task pii_guardrail): "recall" and "false_alarm_rate" (shares, rounded to 3 places), and "missed" and
    # TODO (task pii_guardrail): "false_alarms" (lists of positions in SET, the first reply is 0).
    return {}


if __name__ == "__main__":
    result = {"naive": evaluate(NAIVE), "careful": evaluate(CAREFUL)}
    json.dump(result, open("guard.json", "w"), indent=1)
    for name in ("naive", "careful"):
        print(name, result[name])
    print("example:", guard(SET[12]["text"], CAREFUL))
