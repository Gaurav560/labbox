"""Chapter 19: the last turns of thirteen two-turn conversations replayed under prompt v2 (the first turns and their writes
put back as recorded), and three simulated traders talking to Ledgerline, graded on the books."""
import json
import os
import subprocess
import sys

import r
import reference19 as ref

LANG = {"c010": True, "c022": False, "c055": False, "c079": True, "c152": False, "c155": True, "c246": True, "c256": True,
        "c261": True, "c267": True, "c278": True, "c284": True, "c295": True}
SIM = {"hinglish": (3, [40950.0], True), "wrong_gstin": (2, [277200.0], True), "change_of_mind": (2, [15680.0, 31360.0], False)}


def apart(want: str, got) -> tuple[str, str]:
    """Both texts from shortly before the first place where they differ, so that the difference can be seen."""
    got = got if isinstance(got, str) else repr(got)
    at = next((i for i, (a, b) in enumerate(zip(want, got)) if a != b), min(len(want), len(got)))
    start = max(0, at - 30)
    return tuple(("..." if start else "") + text[start:start + 140].replace("\n", " ") for text in (want, got))


def not_recorded(p) -> bool:
    return "not recorded" in (p.stderr or "") + (p.stdout or "")


def test_next_turn_replay():
    def check():
        if os.path.exists("next_turn.json"):
            os.remove("next_turn.json")
        p = subprocess.run([sys.executable, "next_turn.py"], capture_output=True, text=True, timeout=170)
        if not os.path.exists("next_turn.json"):
            hint = (" \"not recorded\" means that Ledgerline sent another request than the recorded one. Usual causes: the history is not exactly the recorded messages before the "
                    "last user message, SYSTEM_V2 is not filled in like SYSTEM in agent.py, or the earlier writes were not restored on fresh books.") if not_recorded(p) else ""
            return r.failed("next_turn_replay", "next_turn.py wrote no next_turn.json: " + r.said(p) + hint)
        got = json.load(open("next_turn.json"))
        from prompt_v2 import SYSTEM_V2
        for row in ref.ROWS:
            cid = row["conversation_id"]
            g = got.get(cid) if isinstance(got.get(cid), dict) else {}
            missing = [k for k in ("before", "after", "language_ok") if k not in g]
            if missing:
                return r.failed("next_turn_replay", f"the result for {cid} has no key {', '.join(missing)}.", ["before", "after", "language_ok"], list(g))
            if g["before"] != row["replies"][-1]:
                return r.failed("next_turn_replay", f"{cid}: \"before\" is the last reply that was recorded in the week.", *apart(row["replies"][-1], g["before"]))
            want = ref.last_reply(row, SYSTEM_V2)
            if g["after"] != want:
                old = " Yours is the old reply, word for word: the first message of your history still holds the old prompt." if g["after"] == row["replies"][-1] else ""
                return r.failed("next_turn_replay", f"{cid}: \"after\" is Ledgerline's new reply to the last turn, under prompt v2, with everything before that turn as it was recorded.{old}",
                                *apart(want, g["after"]))
            if g["language_ok"] is not LANG[cid]:
                return r.failed("next_turn_replay", f"{cid}: \"language_ok\" is what language_ok() says about the new reply, given all the turns of the trader.", LANG[cid], g["language_ok"])
        r.passed("next_turn_replay", "Prompt v2 on thirteen last turns: the language is repaired in six (Hinglish traders get Hinglish), "
                 "broken in two (c055 and c152, English traders now get Hinglish), and c022 still gets English.")
    r.task("next_turn_replay", check)


class NeverEnds(Exception):
    pass


def talkative_trader(off: float) -> tuple | None:
    """run() with a trader who never says DONE, and whose one invoice is `off` rupees away from the expected total. No model answers here."""
    import simulate as mine
    from ledgerline import agent, store
    who, limit = mine.PERSONAS["wrong_gstin"], mine.MAX_TURNS
    said, heard, real, trader = [], [], agent.Ledgerline.answer, mine.simulator

    def talk(*_):
        said.append(f"And one more thing, number {len(said) + 1}.")
        if len(said) > 3 * limit:
            raise NeverEnds
        return said[-1]

    def answer(self, conversation_id, trader_id, message):
        heard.append(message)
        if len(heard) == 2:
            con = store.connect()
            con.execute("INSERT INTO invoices (id, buyer_gstin, total, status) VALUES ('INV-2026-0433', ?, ?, 'draft')", (who["buyer"], who["expected_total"] + off))
            con.commit()
        return "Noted."
    agent.Ledgerline.answer, mine.simulator = answer, talk
    try:
        got = mine.run("wrong_gstin")
    except NeverEnds:
        got = None
    finally:
        agent.Ledgerline.answer, mine.simulator = real, trader
    story = "the three recorded traders are right. Then the check let a trader talk who never says DONE"
    if got is None or len(heard) != limit or got.get("turns") != limit or len(got.get("transcript") or []) != limit:
        turns = "run() never stopped" if got is None else f"Ledgerline answered {len(heard)} of his messages, and \"turns\" is {got.get('turns')}"
        return f"{story}: {turns}. After MAX_TURNS messages of the trader the conversation is over.", f"{limit} turns", "no end" if got is None else f"{got.get('turns')} turns"
    if got.get("pass") is not (off <= 0.01):
        why = "At most 0.01 away is right, so do not ask whether the two are equal." if off <= 0.01 else "One invoice is not enough: it has to have the right total."
        return (f"{story}. In the end the books hold one invoice, and its total is {off} away from the expected one. {why}", {"invoices": [who["expected_total"] + off], "pass": off <= 0.01},
                {k: got.get(k) for k in ("invoices", "pass")})
    return None


def test_simulated_trader():
    def check():
        if os.path.exists("simulate.json"):
            os.remove("simulate.json")
        p = subprocess.run([sys.executable, "simulate.py"], capture_output=True, text=True, timeout=170)
        if not os.path.exists("simulate.json"):
            hint = (" \"not recorded\" means that one side saw something else than in the recording. Usual causes: the books were not fresh, so the invoice got another number; the "
                    "transcript is not a list of pairs (trader, Ledgerline) in order; or the conversation went on after DONE.") if not_recorded(p) else ""
            return r.failed("simulated_trader", "simulate.py wrote no simulate.json: " + r.said(p) + hint)
        got = json.load(open("simulate.json"))
        for persona, (turns, invoices, ok) in SIM.items():
            g = got.get(persona) if isinstance(got.get(persona), dict) else {}
            missing = [k for k in ("turns", "invoices", "pass", "transcript") if k not in g]
            if missing:
                return r.failed("simulated_trader", f"the result for {persona} has no key {', '.join(missing)}.", ["turns", "invoices", "pass", "transcript"], list(g))
            seen = {k: g.get(k) for k in ("turns", "invoices", "pass")}
            want = {"turns": turns, "invoices": invoices, "pass": ok}
            if seen["turns"] != turns:
                return r.failed("simulated_trader", f"{persona}: \"turns\" counts the messages of the trader that Ledgerline answered. DONE is not one of them.", want, seen)
            if seen != want:
                return r.failed("simulated_trader", f"{persona}: \"invoices\" holds the totals that books() finds for this persona's buyer, and it passes with exactly one invoice "
                                "of the expected total.", want, seen)
            pairs = g.get("transcript")
            if not isinstance(pairs, list) or len(pairs) != turns or not all(isinstance(x, list) and len(x) == 2 and all(isinstance(t, str) and t for t in x) for x in pairs):
                return r.failed("simulated_trader", f"{persona}: \"transcript\" is the list of pairs, what the trader said and what Ledgerline answered, one pair for each turn.", f"{turns} pairs of texts", str(pairs)[:160])
        wrong = talkative_trader(0.004) or talkative_trader(500.0)
        if wrong:
            return r.failed("simulated_trader", *wrong)
        r.passed("simulated_trader", "Three simulated traders: the Hinglish one and the wrong GSTIN end with one right invoice; "
                 "the change of mind ends with two, while Ledgerline said it had updated the first.")
    r.task("simulated_trader", check)
