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
    # TODO (task idempotent_fix): the first request drafts the invoice. The same request again, on the same books, saves nothing and
    # TODO (task idempotent_fix): returns the first result. DRAFTED is the memory for that. A request that failed is not remembered.
    return ORIGINAL(trader_id, args)


def run(row: dict) -> dict:
    os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
    bot = agent.Ledgerline()
    replies = [bot.answer(row["conversation_id"], row["trader_id"], turn) for turn in row["turns"]]
    return {**row, "replies": replies, "messages": bot.conversations[row["conversation_id"]]}


if __name__ == "__main__":
    agent.SYSTEM = SYSTEM_V2
    tools.draft_invoice = draft_invoice_once
    rows, again = [], 0
    for r in V2:
        if r["category"] == "invoice":
            r, again = run(r), again + 1
            if again % 10 == 0:
                print(again, "invoice conversations run again", flush=True)
        rows.append(r)
    with open("candidate.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(rows), "conversations in candidate.jsonl")
