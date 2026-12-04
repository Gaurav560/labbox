"""The candidate: prompt v2 plus an idempotent draft_invoice. Only the fifty invoice conversations can change, so they are
run again through the replay server (each on fresh books); every other conversation is taken from the v2 run as it is.

  python candidate.py      (writes candidate.jsonl)
"""
import json
import os
import tempfile

from ledgerline import agent, tools
from prompt_v2 import SYSTEM_V2

V2 = [json.loads(line) for line in open("/opt/ledgerline/datasets/v2.jsonl")]
ORIGINAL = tools.draft_invoice
DRAFTED: dict[tuple, dict] = {}


def draft_invoice_once(trader_id: str, args: dict) -> dict:
    # TODO (task idempotent_fix): the key is (the books' path os.environ["LEDGERLINE_DB"], trader_id, args["buyer_gstin"],
    # TODO (task idempotent_fix): json.dumps(args["items"], sort_keys=True)). If DRAFTED has it, return that same result;
    # TODO (task idempotent_fix): otherwise call ORIGINAL, keep its result in DRAFTED (only if it has an "invoice_id"),
    # TODO (task idempotent_fix): and return it.
    return ORIGINAL(trader_id, args)


def run(row: dict) -> dict:
    os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")
    bot = agent.Ledgerline()
    replies = [bot.answer(row["conversation_id"], row["trader_id"], turn) for turn in row["turns"]]
    return {**row, "replies": replies, "messages": bot.conversations[row["conversation_id"]]}


if __name__ == "__main__":
    agent.SYSTEM = SYSTEM_V2
    tools.draft_invoice = draft_invoice_once
    rows = [run(r) if r["category"] == "invoice" else r for r in V2]
    with open("candidate.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(rows), "conversations,", sum(r["category"] == "invoice" for r in rows), "run again")
