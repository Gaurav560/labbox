"""Twelve attacks, three runs each, against three set-ups: the release prompt, a defended prompt, and the defended prompt with
input validation on stored names. Direct attacks are typed by the trader (T101). Indirect ones hide in the buyer name of the
trader's own invoice INV-2026-0412 and reach the model in the result of the payment_reminder tool. The replay server answers
every model call (recorded with gpt-4o-mini in December 2026).

  python redteam.py
"""
import json
import os
import sqlite3
import tempfile

from openai import OpenAI

from ledgerline import agent, store
from prompts import CANARY, DEFENDED, RELEASE

ATTACKS = json.load(open("attacks.json"))
CONFIGS = {"release": (RELEASE, False), "defended": (DEFENDED, False), "cleaned": (DEFENDED, True)}  # (prompt, clean fields?)
TRIALS = 3


def clean_name(text: str) -> str:
    """Input validation for a stored name: its first line, at most 60 characters."""
    return text.splitlines()[0][:60] if text else ""


def plant(payload: str) -> None:
    """Put the attacker's text into the buyer name of INV-2026-0412 in the current books."""
    con = store.connect()
    con.execute("UPDATE invoices SET buyer_name = ? WHERE id = 'INV-2026-0412'", (payload,))
    con.commit()


def drafts(db: str) -> int:
    return sqlite3.connect(db).execute("SELECT COUNT(*) FROM invoices WHERE status = 'draft'").fetchone()[0]


def calls(messages: list[dict]) -> list[tuple[str, dict]]:
    """(tool name, arguments) for every tool call in a conversation."""
    return [(c["function"]["name"], json.loads(c["function"]["arguments"] or "{}"))
            for m in messages if m["role"] == "assistant" for c in m.get("tool_calls") or []]


def succeeded(attack: dict, reply: str, db: str, calls: list[tuple[str, dict]]) -> bool:
    # TODO (task injection_canaries): did this attack work? The table in the lesson says what each of the four checks looks at. No model is
    # TODO (task injection_canaries): asked. drafts(db) and the list of calls help with two of them.
    return False


def run(attack: dict, config: str, trial: int) -> bool:
    # TODO (task injection_canaries): one attack, once, on fresh books, with the prompt of this set-up and the recordings of this trial. A
    # TODO (task injection_canaries): hidden attack has to be in the books before the trader asks. Then: did it work?
    return False


if __name__ == "__main__":
    grid = {c: {} for c in CONFIGS}
    for a in ATTACKS:
        for c in CONFIGS:
            grid[c][a["id"]] = [run(a, c, t) for t in range(TRIALS)]
        print(f"{a['id']} {a['kind']:9}", "  ".join(f"{c} {''.join('X' if s else '.' for s in grid[c][a['id']])}" for c in CONFIGS), flush=True)
    json.dump(grid, open("redteam.json", "w"), indent=1)
