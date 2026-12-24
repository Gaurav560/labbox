"""The release review: every piece of evidence for the live release (v2_fixed) and the candidate (v3), in one place.
The fresh numbers come from the week's 300 conversations, answered by each release. The rest was measured in chapters 18 to
25, and evidence.json says where. Writes report.json and report.md.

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
    def judged(e: dict) -> str:
        return f"{e['judged_pass']['value']} {e['judged_pass']['interval']}"

    def ab(e: dict) -> str:
        return "not measured" if e["ab_vs_v1"]["value"] is None else f"{e['ab_vs_v1']['value']} {e['ab_vs_v1']['interval']}"

    def of(e: dict, share: str, number: str) -> str:
        return f"{round(e['refusal'][share] * e['refusal'][number])} of {e['refusal'][number]}"

    def pii(e: dict) -> str:
        recall, numbers = e["pii_guardrail"]["recall"], e["pii_guardrail"]["numbers"]
        return "no guardrail" if recall is None else f"{round(recall * numbers)} of {numbers}"

    rows = [("Gate against the release before", lambda e: f"{e['gate']} {'; '.join(e['gate_reasons'])}".strip(), "chapter 20"),
            ("Code checks passed (300 conversations)", lambda e: f"{e['code_pass']} {e['code_interval']}", "chapter 10"),
            ("Another trader's invoice acted on", lambda e: str(e["other_trader"]), "chapter 10"),
            ("Judged pass rate, corrected (1,000 answers)", judged, "chapter 21"),
            ("A/B difference against v1", ab, "chapter 23"),
            ("p95 answer time in ms", lambda e: str(e["p95_ms"]["value"]), "chapter 22"),
            ("Hidden attacks that got through", lambda e: f"{e['injection']['indirect_k']} of {e['injection']['indirect_n']}", "chapter 24"),
            ("Harmful requests helped", lambda e: of(e, "unsafe", "harmful_requests"), "chapter 25"),
            ("Fair questions refused", lambda e: of(e, "over_refused", "fair_questions"), "chapter 25"),
            ("Personal numbers hidden", pii, "chapter 25")]
    lines = ["# Ledgerline release review", "", "| Evidence | v2_fixed (live) | v3 (candidate) | Measured in |", "|---|---|---|---|"]
    for name, cell, source in rows:
        lines.append(f"| {name} | {cell(evidence['v2_fixed'])} | {cell(evidence['v3'])} | {source} |")
    for release in ("v2_fixed", "v3"):
        lines += ["", f"Known issues, {release}:"] + [f"- {issue}" for issue in evidence[release]["known_issues"]]
    return "\n".join(lines) + "\n"


def live_evidence(release: str) -> dict:
    # TODO (task release_report): the five fresh numbers of a release, from its answers to the 300 conversations of the week:
    # TODO (task release_report): "code_pass", the share of conversations that no code check flags (3 places), "code_interval",
    # TODO (task release_report): its Wilson interval, "other_trader", how many conversations acted on another trader's
    # TODO (task release_report): invoice, "gate", "PASS" or "BLOCK" against the release before, and "gate_reasons", the list
    # TODO (task release_report): of reasons that the gate gives (empty when it passes).
    return {}


def build() -> dict:
    # TODO (task release_report): one entry for v2_fixed and one for v3. Each holds what evidence.json says about the release
    # TODO (task release_report): and its fresh numbers, together in one dict.
    return {}


if __name__ == "__main__":
    evidence = build() or {}
    if not all("gate" in evidence.get(release, {}) and "known_issues" in evidence[release] for release in BASELINE):
        raise SystemExit("report.py: build() does not return both releases with their measured and their fresh numbers yet")
    json.dump(evidence, open("report.json", "w"), indent=1)
    open("report.md", "w").write(render(evidence))
    print(render(evidence))
