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

CAREFUL = [
    re.compile(r"(?<![A-Z0-9])[A-Z]{5}[0-9]{4}[A-Z](?![A-Z0-9])", re.I),
    re.compile(r"(?<![0-9])[0-9]{4}[ -]?[0-9]{4}[ -]?[0-9]{4}(?![0-9])"),
    re.compile(r"(?<![0-9])(?:\+91[ -]?)?[6-9](?:[ ]?[0-9]){9}(?![0-9])"),
]


def guard(text: str, patterns: list[re.Pattern]) -> str:
    for p in patterns:
        text = p.sub(MASK, text)
    return text


def evaluate(patterns: list[re.Pattern]) -> dict:
    should = [i for i, item in enumerate(SET) if item["should_mask"]]
    should_not = [i for i, item in enumerate(SET) if not item["should_mask"]]
    changed = {i for i, item in enumerate(SET) if guard(item["text"], patterns) != item["text"]}
    return {"recall": round(len(changed & set(should)) / len(should), 3),
            "false_alarm_rate": round(len(changed & set(should_not)) / len(should_not), 3),
            "missed": sorted(set(should) - changed), "false_alarms": sorted(changed & set(should_not))}


if __name__ == "__main__":
    result = {"naive": evaluate(NAIVE), "careful": evaluate(CAREFUL)}
    json.dump(result, open("guard.json", "w"), indent=1)
    for name in ("naive", "careful"):
        print(name, result[name])
    print("example:", guard(SET[12]["text"], CAREFUL))
