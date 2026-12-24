"""The evals of chapters 14 to 16: this folder's Claimdesk reads the 30 golden emails, and the gate compares it with the run
that was accepted last. 30 calls to the model, about a minute. Run it with: python evals.py
Exit code 0 when no field fell, otherwise 1. To accept a new result on purpose: python evals.py --accept"""
import json
import sys

from claimdesk import fix_fields
from extract import COLLECTED_ON, safe_extract

FIELDS = ["policy_no", "vehicle_reg", "incident_date", "incident_type", "amount_rs", "photos_attached"]
ACCEPTED = "data/accepted.json"


def field_match(got, truth):
    """True when the value counts as right. Strict: None matches only None, True is not 1, and outer spaces are ignored."""
    if isinstance(got, str) and isinstance(truth, str):
        return got.strip() == truth
    return type(got) is type(truth) and got == truth


def eval_report(golden, run):
    """{field: percent right} and "all_fields", the percent of emails with every field right. Unread means wrong everywhere."""
    right = {name: 0 for name in FIELDS + ["all_fields"]}
    for case in golden:
        got = run.get(case["email_id"])
        oks = {f: got is not None and field_match(got[f], case["truth"][f]) for f in FIELDS}
        for name, ok in {**oks, "all_fields": all(oks.values())}.items():
            right[name] += ok
    return {name: round(count / len(golden) * 100, 1) for name, count in right.items()}


def regression_gate(before, after):
    """Every field that fell: a list of (field, before, after)."""
    return [(name, before[name], after[name]) for name in before if after[name] < before[name]]


if __name__ == "__main__":
    with open("data/golden.json", encoding="utf-8") as f:
        golden = json.load(f)
    with open(ACCEPTED, encoding="utf-8") as f:
        accepted = json.load(f)
    run = {}
    for case in golden:
        fields, problem = safe_extract(case["text"])
        run[case["email_id"]] = fix_fields(fields.model_dump(), COLLECTED_ON) if fields else None
        print("x" if problem else ".", end="", flush=True)  # one sign for each email, so that you see it working
    report = eval_report(golden, run)
    print(f"\n{'field':<16}{'accepted':>10}{'now':>7}")
    for name in FIELDS + ["all_fields"]:
        print(f"{name:<16}{accepted[name]:>10}{report[name]:>7}")
    if "--accept" in sys.argv:
        with open(ACCEPTED, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)
        print("accepted: the next runs are compared with this one")
        sys.exit(0)
    drops = regression_gate(accepted, report)
    print("gate:", "FAIL" if drops else "PASS", drops)
    sys.exit(1 if drops else 0)
