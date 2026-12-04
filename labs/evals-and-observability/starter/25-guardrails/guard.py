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

# TODO (task pii_guardrail): CAREFUL, three patterns that mask only personal numbers:
# TODO (task pii_guardrail): - a PAN that stands alone: not inside a GSTIN (no letter or digit right before or after it);
# TODO (task pii_guardrail): - an Aadhaar: 12 digits as 4-4-4 with optional spaces or hyphens, not part of a longer number;
# TODO (task pii_guardrail): - a mobile: optional +91, then a first digit 6 to 9 and nine more digits, with optional
# TODO (task pii_guardrail):   spaces inside (98250 41873, 7016 552 904), not part of a longer number. Ignore case.
CAREFUL = NAIVE


def guard(text: str, patterns: list[re.Pattern]) -> str:
    for p in patterns:
        text = p.sub(MASK, text)
    return text


def evaluate(patterns: list[re.Pattern]) -> dict:
    # TODO (task pii_guardrail): mask every text of SET; "caught" = items that should be masked and were changed,
    # TODO (task pii_guardrail): "false_alarms" = items that should not be masked but were; {"recall": caught / should,
    # TODO (task pii_guardrail): "false_alarm_rate": false alarms / should-not, both rounded to 3, "missed": ids (the item's
    # TODO (task pii_guardrail): position in SET) of should-mask items left unchanged, "false_alarms": their ids}.
    return {}


if __name__ == "__main__":
    result = {"naive": evaluate(NAIVE), "careful": evaluate(CAREFUL)}
    json.dump(result, open("guard.json", "w"), indent=1)
    for name in ("naive", "careful"):
        print(name, result[name])
    print("example:", guard(SET[12]["text"], CAREFUL))
