"""The reference for chapter 19 (the solution's last_turn, on the learner's own ledgerline package)."""
import json
import os
import tempfile

from ledgerline import store, tools
from ledgerline.agent import Ledgerline

ROWS = [r for r in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl")) if len(r["turns"]) > 1]


def last_reply(row: dict, system_v2: str) -> str:
    os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
    cut = max(i for i, m in enumerate(row["messages"]) if m["role"] == "user")
    trader = store.TRADERS[row["trader_id"]]
    system = system_v2.format(trader=f"{trader['name']} ({trader['gstin']}), {trader['city']}")
    prefix = [{"role": "system", "content": system}] + [dict(m) for m in row["messages"][1:cut]]
    for m in prefix:
        for c in m.get("tool_calls") or []:
            if c["function"]["name"] in ("draft_invoice", "draft_eway_bill"):
                tools.run(c["function"]["name"], json.loads(c["function"]["arguments"]), row["trader_id"], None)
    bot = Ledgerline()
    bot.conversations[row["conversation_id"]] = prefix
    return bot.answer(row["conversation_id"], row["trader_id"], row["turns"][-1])
