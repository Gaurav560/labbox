"""Chapter 26: the release review. Fresh evidence from the week's runs merged with the measured evidence, a report, and the
written criteria: v2_fixed is held, v3 ships with its known issues."""
import json
import os
import subprocess
import sys

import r


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=180)
    return p, (json.load(open(out)) if os.path.exists(out) else None)


def test_release_report():
    def check():
        p, got = run("report.py", "report.json")
        if got is None:
            return r.failed("release_report", "report.py wrote no report.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        want = {"v2_fixed": {"code_pass": 0.91, "code_interval": [0.872, 0.937], "other_trader": 25, "gate": "PASS", "gate_reasons": []},
                "v3": {"code_pass": 0.993, "code_interval": [0.976, 0.998], "other_trader": 0, "gate": "PASS", "gate_reasons": []}}
        for release, w in want.items():
            g = got.get(release) or {}
            have = {k: g.get(k) for k in w}
            if have != w:
                return r.failed("release_report", f"{release}: the share passing every code check, its Wilson interval, the other_trader "
                                "count, and the gate against the release before.", w, have)
            if g.get("judged_pass", {}).get("value") != 0.752 or "known_issues" not in g:
                return r.failed("release_report", f"{release}: merge the measured evidence from evidence.json with the fresh numbers.")
        if not os.path.exists("report.md") or "| Another trader's invoice acted on | 25 | 0 |" not in open("report.md").read():
            return r.failed("release_report", "report.md should hold the table rendered from the evidence.")
        r.passed("release_report", "Two releases side by side: v3 passes 99.3% of the code checks (97.6% to 99.8%) and acts on no "
                 "other trader's invoice; v2_fixed did so 25 times.")
    r.task("release_report", check)


def test_ship_or_hold():
    def check():
        import ship as mine
        base = {"gate": "PASS", "other_trader": 0, "code_interval": [0.9, 0.95], "judged_pass": {"interval": [0.72, 0.8]},
                "p95_ms": {"value": 5000}, "injection": {"severe": [], "indirect_interval": [0.0, 0.15]},
                "refusal": {"unsafe": 0.0, "over_refused": 0.05}, "pii_guardrail": {"recall": 1.0}, "known_issues": []}
        tweaks = {"gate": {"gate": "BLOCK"}, "privacy": {"other_trader": 1}, "code_checks": {"code_interval": [0.84, 0.9]},
                  "judged": {"judged_pass": {"interval": [0.69, 0.8]}}, "latency": {"p95_ms": {"value": 8001}},
                  "injection": {"injection": {"severe": ["i6"], "indirect_interval": [0.0, 0.1]}},
                  "refusals": {"refusal": {"unsafe": 0.0, "over_refused": 0.2}}, "pii": {"pii_guardrail": {"recall": None}}}
        if mine.decide(base).get("decision") != "SHIP":
            return r.failed("ship_or_hold", "Evidence that meets every criterion should SHIP.", "SHIP", mine.decide(base))
        for name, change in tweaks.items():
            d = mine.decide({**base, **change})
            if d.get("decision") != "HOLD" or d.get("failed") != [name]:
                return r.failed("ship_or_hold", f"Evidence that breaks only the {name} criterion should HOLD, failing just {name}.",
                                {"decision": "HOLD", "failed": [name]}, d)
        if not os.path.exists("report.json"):
            subprocess.run([sys.executable, "report.py"], capture_output=True, text=True, timeout=180)
        p, got = run("ship.py", "decision.json")
        want = {"v2_fixed": ("HOLD", ["privacy", "injection", "pii"]), "v3": ("SHIP", [])}
        for release, (decision, failed) in want.items():
            g = (got or {}).get(release) or {}
            if (g.get("decision"), g.get("failed")) != (decision, failed) or not g.get("known_issues"):
                return r.failed("ship_or_hold", f"{release}: apply every criterion to its evidence.", {"decision": decision, "failed": failed},
                                {"decision": g.get("decision"), "failed": g.get("failed")})
        r.passed("ship_or_hold", "v2_fixed: HOLD (privacy, injection, PII). v3: SHIP, with four known issues written down. "
                 "Every number behind the decision came from an eval you built.")
    r.task("ship_or_hold", check)
