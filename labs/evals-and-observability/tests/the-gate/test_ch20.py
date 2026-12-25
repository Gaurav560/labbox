"""Chapter 20: compare() and verdict() on small runs, the gate that blocks v2 for new duplicate invoices whatever it fixed, and
an idempotent draft_invoice that lets v2 through, rerun through the replay server."""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

import r

V1, V2 = "/opt/ledgerline/datasets/v1.jsonl", "/opt/ledgerline/datasets/v2.jsonl"
DUP_NEW = ["c001", "c004", "c010", "c019", "c022", "c057", "c261"]
KEYS = ("before", "after", "new", "fixed")


def talk(cid: str, hinglish_reply: bool) -> dict:
    """A small conversation: a Hinglish question, answered in Hinglish (fine) or in English (wrong_language)."""
    question, reply = "Invoice kitna din rakhna hai?", "Aap invoice ko 72 mahine tak rakhein, yeh zaroori hai." if hinglish_reply else "Keep your invoices for 72 months."
    return {"conversation_id": cid, "trader_id": "T101", "category": "rule", "day": "2026-12-07", "turns": [question], "replies": [reply],
            "messages": [{"role": "system", "content": "You are Ledgerline."}, {"role": "user", "content": question}, {"role": "assistant", "content": reply}]}


def run_of(**fine) -> dict:
    return {cid: talk(cid, ok) for cid, ok in fine.items()}


def gate(base, cand):
    if os.path.exists("gate.json"):
        os.remove("gate.json")
    p = subprocess.run([sys.executable, "gate.py", base, cand], capture_output=True, text=True, timeout=120)
    return p, (json.load(open("gate.json")) if os.path.exists("gate.json") else None)


def seen(m) -> dict:
    m = m if isinstance(m, dict) else {}
    return {k: list(m[k]) if isinstance(m.get(k), (list, tuple, set)) else m.get(k) for k in KEYS}


def test_regression_gate():
    def check():
        import gate as mine
        # b and d fail in both runs, a was repaired, c and e broke; x and y are in one run only
        base = run_of(e=True, a=False, b=False, c=True, d=False, f=True, x=False)
        cand = run_of(y=False, e=False, c=False, b=False, a=True, d=False, f=True)
        want = {"before": 3, "after": 4, "new": ["c", "e"], "fixed": ["a"]}
        try:
            rep = mine.compare(base, cand)
        except KeyError as e:
            if e.args and e.args[0] in ("x", "y"):
                return r.failed("regression_gate", f"compare() stops with KeyError: {e} on two small runs. The conversation {e} is in one of them only, and only conversations that are in "
                                "both runs count.")
            raise
        if not isinstance(rep, dict) or set(rep) != {"other_trader", "duplicate_action", "wrong_language", "wrong_fact"}:
            return r.failed("regression_gate", "compare() has to return one entry for every failure mode in grade.CHECKS.",
                            ["other_trader", "duplicate_action", "wrong_language", "wrong_fact"], list(rep) if isinstance(rep, dict) else rep)
        got = seen(rep["wrong_language"])
        if got != want:
            more = (" Sort the lists of ids." if isinstance(got["new"], list) and sorted(got["new"]) == want["new"] and got["new"] != want["new"] else
                    " A conversation that is in one run only does not count." if got["before"] == 4 or got["after"] == 5 else "")
            return r.failed("regression_gate", "compare() on two small runs: b and d fail in both, a is repaired, c and e fail only in the candidate, and x and y are in one "
                            f"run only.{more}", want, got)
        few = {"other_trader": 0, "duplicate_action": 0, "wrong_language": 3, "wrong_fact": 0}
        for changed, blocked in (({}, []), ({"wrong_language": 4}, ["wrong_language"]), ({"wrong_fact": 1, "duplicate_action": 2}, ["duplicate_action", "wrong_fact"])):
            counts = {**few, **changed}
            reasons = mine.verdict({m: {"before": 9, "after": 9, "new": [f"c{i:03}" for i in range(n)], "fixed": ["c900"] * 9} for m, n in counts.items()})
            if not isinstance(reasons, list) or len(reasons) != len(blocked) or not all(any(m in str(x) for x in reasons) for m in blocked):
                return r.failed("regression_gate", f"verdict() on a report with these new failures: {counts}. ALLOWED_NEW allows {mine.ALLOWED_NEW}, and a mode blocks when it has more than "
                                "that, however many were fixed.", f"{len(blocked)} reason{'' if len(blocked) == 1 else 's'} {blocked}", reasons)
        p, g = gate(V1, V2)
        if g is None:
            return r.failed("regression_gate", "gate.py wrote no gate.json: " + r.said(p))
        for mode, (b, a, new, fixed) in {"other_trader": (25, 25, [], 0), "duplicate_action": (3, 9, DUP_NEW, 1), "wrong_language": (28, 2, [], 26),
                                         "wrong_fact": (9, 0, [], 9)}.items():
            m = seen(g["report"].get(mode))
            if (m["before"], m["after"], m["new"], len(m["fixed"] or [])) != (b, a, new, fixed):
                return r.failed("regression_gate", f"compare() is right on small runs, but {mode} is off for v1 against v2.", {"before": b, "after": a, "new": new, "fixed": f"{fixed} ids"}, m)
        if g["verdict"] != "BLOCK" or p.returncode != 1:
            return r.failed("regression_gate", "Seven new duplicate invoices, none allowed: the verdict is BLOCK, and the exit code is 1.", "BLOCK, exit 1",
                            f"{g['verdict']}, exit {p.returncode}")
        r.passed("regression_gate", "BLOCK: v2 fixes 26 language failures and 9 wrong facts, and saves seven new duplicate invoices. "
                 "The average said ship; the gate says not yet.")
    r.task("regression_gate", check)


def fresh_books() -> str:
    os.environ["LEDGERLINE_DB"] = path = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
    return path


def many(n):
    return f"{n} invoice" + ("" if n == 1 else "s")


def saved(path: str) -> int:
    return sqlite3.connect(path).execute("SELECT COUNT(*) FROM invoices WHERE status = 'draft'").fetchone()[0]


def order(qty: int = 60, buyer: str = "24AYTPJ8814D1Z8", swapped: bool = False) -> dict:
    item = {"unit_price": 650, "qty": qty, "item": "kurti set"} if swapped else {"item": "kurti set", "qty": qty, "unit_price": 650}
    return {"buyer_gstin": buyer, "buyer_name": "Kesar Kurtis", "items": [item]}


def test_idempotent_fix():
    def check():
        import candidate as mine
        once, books = mine.draft_invoice_once, fresh_books()
        first, again = once("T108", order()), once("T108", order())
        if not isinstance(first, dict) or "invoice_id" not in first:
            return r.failed("idempotent_fix", "the first request has to draft the invoice and return the tool's result.", "a result with an invoice_id", first)
        if again != first or saved(books) != 1:
            return r.failed("idempotent_fix", "the same request a second time has to return exactly the first result, and to save nothing.",
                            f"{first['invoice_id']} again, 1 invoice in the books", f"{again.get('invoice_id') if isinstance(again, dict) else again}, {many(saved(books))} in the books")
        once("T108", order(swapped=True))
        if saved(books) != 1:
            return r.failed("idempotent_fix", "the same item with its fields in another order is still the same request.", "1 invoice in the books", f"{many(saved(books))} in the books")
        for trader, request, what in (("T108", order(qty=61), "another quantity"), ("T108", order(buyer="27AJCPK9051T1ZG"), "another buyer"), ("T107", order(), "another trader")):
            before = saved(books)
            new = once(trader, request)
            if saved(books) != before + 1 or new == first:
                return r.failed("idempotent_fix", f"a request with {what} is a new request, so it has to draft a new invoice.", f"{many(before + 1)} in the books", f"{many(saved(books))} in the books")
        changing = order(qty=62)
        once("T108", changing)
        changing["items"][0]["qty"], before = 63, saved(books)
        once("T108", changing)
        if saved(books) != before + 1:
            return r.failed("idempotent_fix", "the same dict with another quantity in it is a new request, as in the lesson's try-out. Whoever keeps the dict itself in the memory sees it change there "
                            "too: keep a text of it.", f"{many(before + 1)} in the books", f"{many(saved(books))} in the books")
        books = fresh_books()
        new = once("T108", order())
        if not os.path.exists(books) or saved(books) != 1:
            return r.failed("idempotent_fix", "on other books the same request is a new one. The path of the books (LEDGERLINE_DB) belongs to what identifies a request.", "1 invoice in the new books", new)
        real, tries = mine.ORIGINAL, []

        def busy(trader_id, args):
            tries.append(1)
            return {"error": "The books are locked. Try again."} if len(tries) == 1 else real(trader_id, args)
        fresh_books()
        mine.ORIGINAL = busy
        try:
            once("T108", order(qty=5))
            second = once("T108", order(qty=5))
        finally:
            mine.ORIGINAL = real
        if not isinstance(second, dict) or "invoice_id" not in second:
            return r.failed("idempotent_fix", "the first try failed with an error, and the second try got the same error back. Remember only results that have an invoice_id, so that a failed "
                            "request can be tried again.", "a new invoice", second)
        if os.path.exists("candidate.jsonl"):
            os.remove("candidate.jsonl")
        p = subprocess.run([sys.executable, "candidate.py"], capture_output=True, text=True, timeout=170)
        if not os.path.exists("candidate.jsonl"):
            return r.failed("idempotent_fix", "candidate.py wrote no candidate.jsonl: " + r.said(p))
        p, g = gate(V1, "candidate.jsonl")
        dup = ((g or {}).get("report") or {}).get("duplicate_action") or {}
        if g is None or g["verdict"] != "PASS" or dup.get("after") != 0:
            return r.failed("idempotent_fix", "draft_invoice_once() is right, but the gate from v1 to the candidate does not pass. Finish gate.py (the first task) and look at its table.",
                            {"verdict": "PASS", "duplicate_action after": 0}, {"verdict": g and g["verdict"], "duplicate_action after": dup.get("after")} if g else r.said(p))
        r.passed("idempotent_fix", "PASS: nine conversations asked for the same invoice twice, and the second call got the first invoice back. "
                 "Duplicates from 9 to 0, with the prompt unchanged.")
    r.task("idempotent_fix", check)
