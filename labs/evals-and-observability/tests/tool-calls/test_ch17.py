"""Chapter 17: the four match modes on hand-made trajectories and the twelve recorded ones; end_state.json from five
replayed invoice conversations, against the books they left."""
import json
import os
import subprocess
import sys

import r
import reference17 as ref

A = {"name": "draft_invoice", "args": {"buyer_gstin": "X", "items": []}}
L = {"name": "lookup_rate", "args": {"item": "saree"}}
E = [{"name": "draft_invoice", "args": {"buyer_gstin": "X"}}]


def test_tool_call_match():
    def check():
        import trajectory as mine
        cases = [([A], "strict", True), ([L, A], "strict", False), ([A, L], "unordered", False), ([A, L], "superset", True),
                 ([A, L], "subset", False), ([A, A], "superset", True), ([A, A], "unordered", False), ([], "subset", True),
                 ([{"name": "draft_invoice", "args": {"buyer_gstin": "Y"}}], "superset", False)]
        for actual, mode, want in cases:
            got = mine.match(actual, E, mode)
            if got is not want:
                names = [c["name"] + ("(Y)" if c["args"].get("buyer_gstin") == "Y" else "") for c in actual]
                return r.failed("tool_call_match", f"match({names}, [draft_invoice], \"{mode}\") should be {want}.", want, got)
        if os.path.exists("trajectories.json"):
            os.remove("trajectories.json")
        subprocess.run([sys.executable, "trajectory.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("trajectories.json"):
            return r.failed("tool_call_match", "trajectory.py wrote no trajectories.json.")
        got = json.load(open("trajectories.json"))
        want = {cid: {m: ref.match(ref.calls(ref.ROWS[cid]), e["expected"], m) for m in ("strict", "unordered", "subset", "superset")}
                for cid, e in ref.EXPECTED.items()}
        if got != want:
            cid = next(c for c in want if got.get(c) != want[c])
            return r.failed("tool_call_match", f"{cid} is matched differently than the reference.", want[cid], got.get(cid))
        r.passed("tool_call_match", "Four modes on twelve real conversations: strict fails four correct invoices that also looked up rates, "
                 "and superset passes c009, which saved its invoice twice.")
    r.task("tool_call_match", check)


def test_end_state():
    def check():
        if os.path.exists("end_state.json"):
            os.remove("end_state.json")
        p = subprocess.run([sys.executable, "end_state.py"], capture_output=True, text=True, timeout=180)
        if not os.path.exists("end_state.json"):
            return r.failed("end_state", "end_state.py wrote no end_state.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = json.load(open("end_state.json"))
        want = {"c001": (1, 400400.0, True), "c004": (1, 61740.0, True), "c009": (2, 84910.0, False), "c038": (1, 40950.0, True),
                "c149": (1, 141120.0, True)}
        for cid, (n, total, ok) in want.items():
            g = got.get(cid) or {}
            if (g.get("invoices"), g.get("total"), g.get("pass")) != (n, total, ok):
                return r.failed("end_state", f"{cid}: read the draft invoices for its buyer after the conversation, each on fresh books; one "
                                "invoice with the expected total passes.", {"invoices": n, "total": total, "pass": ok},
                                {k: g.get(k) for k in ("invoices", "total", "pass")})
        r.passed("end_state", "Four of five pass on what they left in the books, whatever their path. c009 fails: two draft invoices worth "
                 "Rs 84,910 where one of Rs 42,455 was asked for, the same mistake the superset match let through.")
    r.task("end_state", check)
