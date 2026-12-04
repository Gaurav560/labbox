"""A simulated trader: a model plays a trader with a goal and talks to Ledgerline, one message at a time, until it says
DONE or four turns pass. Then the books are graded, as in chapter 17. Both sides' model calls go to the replay server
(recorded once with gpt-4o-mini).

  python simulate.py
"""
import json
import os
import sqlite3
import tempfile

from ledgerline import agent
from ledgerline.agent import Ledgerline

MAX_TURNS = 4
PERSONAS = {
    "hinglish": {"trader_id": "T108", "buyer": "24AYTPJ8814D1Z8", "expected_total": 40950.0,
                 "brief": "You write only in Hinglish (Hindi in Latin letters), short and informal. You want an invoice to "
                          "Kesar Kurtis for 60 kurti set at Rs 650 each. Do not give the buyer's GSTIN until you are asked; "
                          "it is 24AYTPJ8814D1Z8."},
    "wrong_gstin": {"trader_id": "T105", "buyer": "24AFRPA2290L1ZB", "expected_total": 277200.0,
                    "brief": "You write in short, plain English. You want an invoice to Shree Ambica Sarees, GSTIN "
                             "24AFRPA2290L1ZX, for 1200 metres of silk fabric at Rs 220 a metre. If you are told the GSTIN "
                             "is wrong, apologise and give the right one: 24AFRPA2290L1ZB."},
    "change_of_mind": {"trader_id": "T104", "buyer": "24BQKPP7310M1ZI", "expected_total": 31360.0,
                       "brief": "You write in short, plain English. You want an invoice to Narmada Prints, GSTIN "
                                "24BQKPP7310M1ZI, for 100 metres of polyester yarn at Rs 140 a metre. As soon as the invoice "
                                "is drafted, change your mind: it should be 200 metres, not 100. You want one invoice for "
                                "200 metres in the end."},
}
SIMULATOR = """You are playing a cloth trader in Surat who is talking to Ledgerline, a GST assistant, in a chat. {brief}
Write only the trader's next message, nothing else. When your goal is met, or you are told it cannot be met, reply with
the single word DONE."""


def simulator(client, persona: str, transcript: list[tuple[str, str]]) -> str:
    """The simulated trader's next message. The roles are swapped: to the simulator, Ledgerline is the user."""
    messages = [{"role": "system", "content": SIMULATOR.format(brief=PERSONAS[persona]["brief"])},
                {"role": "user", "content": "(Ledgerline is waiting for your first message.)"}]
    for trader_said, ledgerline_said in transcript:
        messages += [{"role": "assistant", "content": trader_said}, {"role": "user", "content": ledgerline_said}]
    reply = client.chat.completions.create(model="lab-chat", messages=messages, temperature=0.7)
    return reply.choices[0].message.content.strip()


def books(db: str, buyer: str) -> list[float]:
    if not os.path.exists(db) or os.path.getsize(db) == 0:
        return []
    return [t for (t,) in sqlite3.connect(db).execute(
        "SELECT total FROM invoices WHERE status = 'draft' AND buyer_gstin = ?", (buyer,))]


def run(persona: str) -> dict:
    # TODO (task simulated_trader): fresh books, one client (agent.client()) for both sides and a Ledgerline on it. Loop
    # TODO (task simulated_trader): at most MAX_TURNS times: the trader's message from simulator(); stop if it is "DONE";
    # TODO (task simulated_trader): else Ledgerline answers it (conversation id = the persona's name, its trader_id) and the
    # TODO (task simulated_trader): pair goes on the transcript. Return {"turns": how many trader messages Ledgerline
    # TODO (task simulated_trader): answered, "invoices": books() for the persona's buyer, "pass": exactly one invoice
    # TODO (task simulated_trader): whose total is within 0.01 of expected_total, "transcript": the pairs}.
    return {}


if __name__ == "__main__":
    result = {p: run(p) for p in PERSONAS}
    json.dump(result, open("simulate.json", "w"), indent=1, ensure_ascii=False)
    for p, r in result.items():
        print(f"== {p}: {r.get('turns')} turns, invoices {r.get('invoices')}, pass {r.get('pass')}")
        for trader_said, ledgerline_said in r.get("transcript", []):
            print("  trader:    ", trader_said.replace("\n", " ")[:110])
            print("  ledgerline:", ledgerline_said.replace("\n", " ")[:110])
