"""The release gate: the same conversations, run by the current release (baseline) and by the candidate, through the
code checks. A release is blocked when a failure mode has more new failures (failing now, passing before) than its
rule allows; improvements elsewhere do not buy them back. Exit code 1 on BLOCK, so CI stops.

  python gate.py BASELINE.jsonl CANDIDATE.jsonl
"""
import json
import sys

import grade

ALLOWED_NEW = {"other_trader": 0, "duplicate_action": 0, "wrong_fact": 0, "wrong_language": 3}


def load(path: str) -> dict[str, dict]:
    return {r["conversation_id"]: r for r in map(json.loads, open(path))}


def show(report: dict, verdict: list[str]) -> None:
    print(f"{'mode':18}{'before':>7}{'after':>7}{'new':>5}{'fixed':>7}{'allowed':>9}")
    for mode, m in report.items():
        print(f"{mode:18}{m['before']:>7}{m['after']:>7}{len(m['new']):>5}{len(m['fixed']):>7}{ALLOWED_NEW[mode]:>9}",
              " ".join(m["new"][:8]))
    print("VERDICT:", "BLOCK" if verdict else "PASS", "; ".join(verdict))


def compare(baseline: dict[str, dict], candidate: dict[str, dict]) -> dict:
    # TODO (task regression_gate): for each mode in grade.CHECKS, over the conversation ids both runs share: the ids
    # TODO (task regression_gate): failing in each run, then {"before": count in baseline, "after": count in candidate,
    # TODO (task regression_gate): "new": sorted ids failing in candidate but not in baseline, "fixed": sorted ids
    # TODO (task regression_gate): failing in baseline but not in candidate}.
    return {}


def verdict(report: dict) -> list[str]:
    # TODO (task regression_gate): one reason per mode with more new failures than ALLOWED_NEW allows, like
    # TODO (task regression_gate): "duplicate_action: 7 new, 0 allowed"; an empty list means PASS.
    return ["not written yet"]


if __name__ == "__main__":
    report = compare(load(sys.argv[1]), load(sys.argv[2]))
    reasons = verdict(report)
    show(report, reasons)
    json.dump({"report": report, "verdict": "BLOCK" if reasons else "PASS", "reasons": reasons}, open("gate.json", "w"), indent=1)
    sys.exit(1 if reasons else 0)
