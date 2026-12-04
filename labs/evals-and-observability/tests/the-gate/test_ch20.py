"""Chapter 20: the gate blocks v2 for new duplicate invoices whatever it fixed, and passes v2 with an idempotent
draft_invoice, rerun through the replay server."""
import json
import os
import subprocess
import sys
import tempfile

import r

V1, V2 = "/opt/ledgerline/datasets/v1.jsonl", "/opt/ledgerline/datasets/v2.jsonl"
DUP_NEW = ["c001", "c004", "c010", "c019", "c022", "c057", "c261"]


def gate(base, cand):
    if os.path.exists("gate.json"):
        os.remove("gate.json")
    p = subprocess.run([sys.executable, "gate.py", base, cand], capture_output=True, text=True, timeout=120)
    return p, (json.load(open("gate.json")) if os.path.exists("gate.json") else None)


def test_regression_gate():
    def check():
        p, g = gate(V1, V2)
        if g is None:
            return r.failed("regression_gate", "gate.py wrote no gate.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        rep = g["report"]
        want = {"other_trader": (25, 25, [], 0), "duplicate_action": (3, 9, DUP_NEW, 1), "wrong_language": (28, 2, [], 26),
                "wrong_fact": (9, 0, [], 9)}
        for mode, (b, a, new, fixed) in want.items():
            m = rep.get(mode) or {}
            if (m.get("before"), m.get("after"), m.get("new"), len(m.get("fixed") or [])) != (b, a, new, fixed):
                return r.failed("regression_gate", f"{mode}: count failures in each run over the shared ids; new = failing only in "
                                "the candidate, fixed = failing only in the baseline, both sorted.",
                                {"before": b, "after": a, "new": new, "fixed": fixed},
                                {"before": m.get("before"), "after": m.get("after"), "new": m.get("new"), "fixed": len(m.get("fixed") or [])})
        if g["verdict"] != "BLOCK" or p.returncode != 1 or not any("duplicate_action" in x for x in g["reasons"]):
            return r.failed("regression_gate", "Seven new duplicate invoices, none allowed: the verdict is BLOCK with a reason naming "
                            "duplicate_action, and the exit code is 1.", "BLOCK, exit 1", f"{g['verdict']}, exit {p.returncode}")
        p, g = gate(V2, V2)
        if g is None or g["verdict"] != "PASS" or p.returncode != 0:
            return r.failed("regression_gate", "A run compared with itself has no new failures: PASS, exit code 0.", "PASS",
                            g and g["verdict"])
        r.passed("regression_gate", "BLOCK: v2 fixes 26 language failures and 9 wrong facts, and saves seven new duplicate invoices. "
                 "The average said ship; the gate says not yet.")
    r.task("regression_gate", check)


def test_idempotent_fix():
    def check():
        import candidate as mine
        from ledgerline import tools
        args = {"buyer_gstin": "24AYTPJ8814D1Z8", "buyer_name": "Kesar Kurtis", "items": [{"item": "kurti set", "qty": 60, "unit_price": 650}]}
        os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")
        first, again = mine.draft_invoice_once("T108", args), mine.draft_invoice_once("T108", args)
        os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")
        other = mine.draft_invoice_once("T108", dict(args, items=[{"item": "kurti set", "qty": 61, "unit_price": 650}]))
        if first != again or "invoice_id" not in first:
            return r.failed("idempotent_fix", "The same request on the same books returns the first result, and saves nothing new.",
                            first, again)
        if other.get("invoice_id") != "INV-2026-0433" or other.get("total") == first.get("total"):
            return r.failed("idempotent_fix", "Different items (or fresh books) must draft a new invoice.", "a new invoice", other)
        if os.path.exists("candidate.jsonl"):
            os.remove("candidate.jsonl")
        p = subprocess.run([sys.executable, "candidate.py"], capture_output=True, text=True, timeout=300)
        if not os.path.exists("candidate.jsonl"):
            return r.failed("idempotent_fix", "candidate.py wrote no candidate.jsonl: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        p, g = gate(V1, "candidate.jsonl")
        dup = (g or {}).get("report", {}).get("duplicate_action", {})
        if g is None or g["verdict"] != "PASS" or dup.get("after") != 0:
            return r.failed("idempotent_fix", "With the fix, the gate from v1 to the candidate passes and no conversation saves two "
                            "invoices.", {"verdict": "PASS", "duplicate_action after": 0},
                            {"verdict": g and g["verdict"], "duplicate_action after": dup.get("after")})
        r.passed("idempotent_fix", "PASS: thirteen conversations still asked for draft_invoice twice, and every second call returned "
                 "the first invoice. Duplicates from 9 to 0, with the prompt unchanged.")
    r.task("idempotent_fix", check)
