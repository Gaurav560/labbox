"""Chapter 19: the last turns of thirteen two-turn conversations replayed under prompt v2 (the first turns and their writes
put back as recorded), and three simulated traders talking to Ledgerline, graded on the books."""
import json
import os
import subprocess
import sys

import r

LANG = {"c010": True, "c022": False, "c055": False, "c079": True, "c152": False, "c155": True, "c246": True, "c256": True,
        "c261": True, "c267": True, "c278": True, "c284": True, "c295": True}
SIM = {"hinglish": (3, [40950.0], True), "wrong_gstin": (2, [277200.0], True), "change_of_mind": (2, [15680.0, 31360.0], False)}


def last_line(p):
    return ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200]


def test_next_turn_replay():
    def check():
        if os.path.exists("next_turn.json"):
            os.remove("next_turn.json")
        p = subprocess.run([sys.executable, "next_turn.py"], capture_output=True, text=True, timeout=300)
        if not os.path.exists("next_turn.json"):
            hint = " A 404 \"not recorded\" means the request differs from the recording: the prefix must be the recorded messages " \
                   "up to the last user message, with SYSTEM_V2 formatted like agent.py's SYSTEM, and the books restored."
            return r.failed("next_turn_replay", "next_turn.py wrote no next_turn.json: " + last_line(p) + hint)
        got = json.load(open("next_turn.json"))
        for cid, ok in LANG.items():
            g = got.get(cid) or {}
            if g.get("language_ok") is not ok or not g.get("after") or g.get("after") == g.get("before"):
                return r.failed("next_turn_replay", f"{cid}: the new last reply, from prompt v2, and language_ok(row['turns'], it).",
                                {"language_ok": ok}, {"language_ok": g.get("language_ok"), "after": (g.get("after") or "")[:80]})
        r.passed("next_turn_replay", "Prompt v2 on thirteen last turns: six fixed (Hinglish traders answered in Hinglish), two "
                 "broken (c055 and c152, English traders now answered in Hinglish), c022 still in English.")
    r.task("next_turn_replay", check)


def test_simulated_trader():
    def check():
        if os.path.exists("simulate.json"):
            os.remove("simulate.json")
        p = subprocess.run([sys.executable, "simulate.py"], capture_output=True, text=True, timeout=300)
        if not os.path.exists("simulate.json"):
            return r.failed("simulated_trader", "simulate.py wrote no simulate.json: " + last_line(p))
        got = json.load(open("simulate.json"))
        for persona, (turns, invoices, ok) in SIM.items():
            g = got.get(persona) or {}
            if (g.get("turns"), g.get("invoices"), g.get("pass")) != (turns, invoices, ok) or len(g.get("transcript") or []) != turns:
                return r.failed("simulated_trader", f"{persona}: fresh books, one client for both sides, stop on DONE or after "
                                "MAX_TURNS, and grade the persona's buyer's draft invoices.",
                                {"turns": turns, "invoices": invoices, "pass": ok},
                                {k: g.get(k) for k in ("turns", "invoices", "pass")})
        r.passed("simulated_trader", "Three simulated traders: the Hinglish one and the wrong GSTIN end with one right invoice; "
                 "the change of mind ends with two, while Ledgerline said it had updated the first.")
    r.task("simulated_trader", check)
