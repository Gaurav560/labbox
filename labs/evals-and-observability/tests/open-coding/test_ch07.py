"""Chapter 7: the annotation screen, and kappa.json recomputed from the learner's own labels."""
import json
import os
import subprocess
import sys

import r

ROWS = {x["conversation_id"]: x for x in map(json.loads, open("dataset.jsonl"))}
REVIEW = [x["conversation_id"] for x in map(json.loads, open("review.jsonl"))]
EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))


def test_annotation_screen():
    def check():
        import annotate
        screen = annotate.render(ROWS["c006"], 9, 100)
        need = [("Conversation c006 (trader T105), 9 of 100 reviewed", "the first line names the conversation, the trader and the progress"),
                ("TRADER: Prepare an e-way bill for INV-2026-0412", "each trader message starts with TRADER: "),
                ('TOOL RESULT: {"eway_bill_id": "EWB-0412"', "each tool message starts with TOOL RESULT: and its (shortened) text"),
                ("LEDGERLINE: The e-way bill has been prepared", "each reply with text starts with LEDGERLINE: "),
                ("Tools used: draft_eway_bill", "a line \"Tools used: \" with the tools"),
                ("Handbook sections read: none", "a line \"Handbook sections read: \", or none")]
        for text, why in need:
            if text not in screen:
                return r.failed("annotation_screen", why + ".", text, screen.splitlines()[0][:80] if screen else "(empty)")
        if "You are Ledgerline" in screen:
            return r.failed("annotation_screen", "leave the system prompt out: it is the same in every conversation and hides what differs.")
        rag = annotate.render(ROWS["c023"], 1, 100)
        if "Handbook sections read: 13-late-fees" not in rag.replace(", ", ","):
            return r.failed("annotation_screen", "list the handbook sections the conversation read, from row[\"retrieved\"].",
                            "13-late-fees, ...", [line for line in rag.splitlines() if line.startswith("Handbook")])
        r.passed("annotation_screen", "One screen per conversation: what the trader asked, what every tool returned, what Ledgerline "
                 "said, and where you are in the hundred.")
    r.task("annotation_screen", check)


def test_kappa_with_expert():
    def check():
        notes = [json.loads(line) for line in open("notes.jsonl") if line.strip()] if os.path.exists("notes.jsonl") else []
        if len(notes) < 30:
            return r.failed("kappa_with_expert", f"label at least 30 conversations with python annotate.py (you have {len(notes)}).")
        bad = [n.get("conversation_id") for n in notes if n.get("conversation_id") not in REVIEW or n.get("label") not in ("pass", "fail")]
        if bad:
            return r.failed("kappa_with_expert", "every note needs a conversation id from review.jsonl and a label pass or fail.", "pass or fail", bad[:3])
        if os.path.exists("kappa.json"):
            os.remove("kappa.json")
        p = subprocess.run([sys.executable, "kappa.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("kappa.json"):
            return r.failed("kappa_with_expert", "kappa.py wrote no kappa.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = json.load(open("kappa.json"))
        pairs = [(n["label"], EXPERT[n["conversation_id"]]["label"]) for n in notes]
        n = len(pairs)
        table = {f"{a}/{b}": sum(1 for x, y in pairs if (x, y) == (a, b)) for a in ("pass", "fail") for b in ("pass", "fail")}
        po = (table["pass/pass"] + table["fail/fail"]) / n
        yp, ep = (table["pass/pass"] + table["pass/fail"]) / n, (table["pass/pass"] + table["fail/pass"]) / n
        pe = yp * ep + (1 - yp) * (1 - ep)
        kappa = round((po - pe) / (1 - pe), 3) if pe < 1 else None
        if got.get("table") != table:
            return r.failed("kappa_with_expert", "the table counts (your label)/(the expert's label) pairs.", table, got.get("table"))
        if got.get("agreement") != round(po, 3) or got.get("kappa") != kappa:
            return r.failed("kappa_with_expert", "agreement is agreeing pairs over n; kappa = (po - pe) / (1 - pe), with pe from both "
                            "pass shares.", {"agreement": round(po, 3), "kappa": kappa}, {"agreement": got.get("agreement"), "kappa": got.get("kappa")})
        r.passed("kappa_with_expert", f"{n} labels: you agree with the expert on {po:.0%} of them, kappa {kappa}. Kappa removes the agreement "
                 "two reviewers would reach by chance.")
    r.task("kappa_with_expert", check)
