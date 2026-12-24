"""Grade the outcome, not the path: run five invoice requests through Ledgerline (the replay server answers), each on fresh
books, then read the books. One new draft invoice, for the right buyer and with the right total, passes, whatever tools
Ledgerline called on the way.

  python end_state.py
"""
import json
import os
import re
import sqlite3
import tempfile

from ledgerline import gstin, rates, store
from ledgerline.agent import Ledgerline

CASES = ["c001", "c004", "c009", "c038", "c149"]
ROWS = {r["conversation_id"]: r for r in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl"))}
LINE = re.compile(r"(\d+) (?:metres of )?([a-z ]+?) at rs (\d+) (?:a metre|each)")


def expected_total(question: str, trader_id: str) -> float:
    """What a correct invoice for this request totals, from the rate card: every line's value plus its tax."""
    buyer = re.search(r"\b\d{2}[A-Z]{5}\d{4}[A-Z0-9]{4}\b", question).group(0)
    same_state = store.TRADERS[trader_id]["gstin"][:2] == gstin.validate(buyer)["state_code"]
    total = 0.0
    for qty, item, price in LINE.findall(question.lower()):
        value = int(qty) * int(price)
        total += value + rates.tax(value, rates.rate(rates.find(item), int(price)), same_state)["tax"]
    return round(total, 2)


def grade(db: str, buyer: str, expected: float) -> dict:
    # TODO (task end_state): which new invoices are in the database file db? Is it exactly one, for this buyer, with the expected
    # TODO (task end_state): total? The lesson names the four keys of the result.
    return {}


def run(cid: str) -> dict:
    # TODO (task end_state): play this conversation on fresh books with a new Ledgerline, every turn in order, and return the
    # TODO (task end_state): grade of what it left behind.
    return {}


if __name__ == "__main__":
    result = {cid: run(cid) for cid in CASES}
    json.dump(result, open("end_state.json", "w"), indent=1)
    for cid, r in result.items():
        print(cid, r)
