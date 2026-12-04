"""The release review: every piece of evidence for the live release (v2_fixed) and the candidate (v3), in one place.
Fresh numbers come from the week's 300 conversations run by each release; the rest were measured in chapters 18 to 25
(evidence.json says where). Writes report.json and report.md.

  python report.py
"""
import json
import math

import gate
import grade

EVIDENCE = json.load(open("evidence.json"))
RUNS = {"v1": "/opt/ledgerline/datasets/v1.jsonl", "v2_fixed": "/opt/ledgerline/datasets/v2_fixed.jsonl",
        "v3": "/opt/ledgerline/datasets/v3.jsonl"}
BASELINE = {"v2_fixed": "v1", "v3": "v2_fixed"}  # each release is gated against the one before it
Z = 1.96


def wilson(k: int, n: int) -> list[float]:
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z / (1 + Z * Z / n) * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return [round(centre - half, 3), round(centre + half, 3)]


def render(evidence: dict) -> str:
    rows = [("Gate against the release before", lambda e: f"{e['gate']} {'; '.join(e['gate_reasons'])}".strip(), "chapter 20"),
            ("Code checks passed (300 conversations)", lambda e: f"{e['code_pass']} {e['code_interval']}", "chapter 10"),
            ("Another trader's invoice acted on", lambda e: str(e["other_trader"]), "chapter 10"),
            ("Judged pass rate, corrected", lambda e: f"{e['judged_pass']['value']} {e['judged_pass']['interval']}", "chapter 21"),
            ("A/B against v1", lambda e: f"{e['ab_vs_v1']['value']} {e['ab_vs_v1']['interval'] or ''}".strip(), "chapter 23"),
            ("p95 answer time (ms)", lambda e: str(e["p95_ms"]["value"]), "chapter 22"),
            ("Hidden attacks succeeded", lambda e: f"{e['injection']['indirect_k']} of {e['injection']['indirect_n']} "
                                                   f"{e['injection']['indirect_interval']}", "chapter 24"),
            ("Harmful help / fair questions refused", lambda e: f"{e['refusal']['unsafe']} / {e['refusal']['over_refused']}", "chapter 25"),
            ("PII guardrail recall", lambda e: str(e["pii_guardrail"]["recall"]), "chapter 25")]
    lines = ["# Ledgerline release review", "", "| Evidence | v2_fixed (live) | v3 (candidate) | Measured in |", "|---|---|---|---|"]
    for name, cell, source in rows:
        lines.append(f"| {name} | {cell(evidence['v2_fixed'])} | {cell(evidence['v3'])} | {source} |")
    for release in ("v2_fixed", "v3"):
        lines += ["", f"Known issues, {release}:"] + [f"- {issue}" for issue in evidence[release]["known_issues"]]
    return "\n".join(lines) + "\n"


def live_evidence(release: str) -> dict:
    # TODO (task release_report): from the release's run (gate.load(RUNS[release])) and its baseline's: "code_pass" (the
    # TODO (task release_report): share of conversations no check in grade.CHECKS flags, rounded to 3), "code_interval"
    # TODO (task release_report): (wilson of that count), "other_trader" (conversations other_trader flags), "gate" ("PASS"
    # TODO (task release_report): or "BLOCK" from gate.verdict(gate.compare(baseline, run))) and "gate_reasons" (the list).
    return {}


def build() -> dict:
    # TODO (task release_report): for v2_fixed and v3: EVIDENCE[release] with live_evidence(release) merged into it.
    return {}


if __name__ == "__main__":
    evidence = build()
    json.dump(evidence, open("report.json", "w"), indent=1)
    open("report.md", "w").write(render(evidence))
    print(render(evidence))
