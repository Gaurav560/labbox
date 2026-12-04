"""N-1 replay: test a change on the last turn of real conversations without letting the earlier turns drift. The first
turns come from the recording, word for word, and their writes are put back into fresh books; only the last reply is new,
from prompt v2.

  python next_turn.py
"""
import json
import os
import re
import tempfile

from ledgerline import store, tools
from ledgerline.agent import Ledgerline
from prompt_v2 import SYSTEM_V2

ROWS = [r for r in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl")) if len(r["turns"]) > 1]
HI_Q = re.compile(r"\b(banao|kya|hai|kitna|batao|bana|baaki|lagega|lagta|sahi|mein|wali|pe|iska|bhi|do)\b", re.I)
HI_R = re.compile(r"\b(hai|hain|nahi|aap|aapka|aapko|mein|par|toh|ko|se|hoga|ke|ka|ki|lagega|kar|gaya|gayi|diya|agar|aur|koi|"
                  r"chahiye|batao|bataiye)\b", re.I)
WRITES = ("draft_invoice", "draft_eway_bill")


def language_ok(turns: list[str], reply: str) -> bool:
    """The trader's style is Hinglish if any of their messages is; a Hinglish trader gets two or more Hinglish words back,
    an English trader at most one."""
    hinglish = any(HI_Q.search(t) for t in turns)
    words = len(HI_R.findall(reply))
    return words >= 2 if hinglish else words <= 1


def restore(row: dict, history: list[dict]) -> None:
    """Put back what the earlier turns wrote: run their recorded draft_invoice and draft_eway_bill calls again, in order,
    on the current (fresh) books. Replaying the messages alone would leave the books empty."""
    for m in history:
        for c in m.get("tool_calls") or []:
            if c["function"]["name"] in WRITES:
                tools.run(c["function"]["name"], json.loads(c["function"]["arguments"]), row["trader_id"], None)


def last_turn(row: dict) -> dict:
    # TODO (task next_turn_replay): fresh books (LEDGERLINE_DB = a new temp file). The prefix is row["messages"] up to (not
    # TODO (task next_turn_replay): including) the last message with role "user", with its first message (the system
    # TODO (task next_turn_replay): prompt) replaced by SYSTEM_V2 formatted the way agent.py formats SYSTEM. restore() the
    # TODO (task next_turn_replay): prefix's writes, give a new Ledgerline the prefix as bot.conversations[cid], answer the
    # TODO (task next_turn_replay): last turn, and return {"before": the recorded last reply, "after": the new one,
    # TODO (task next_turn_replay): "language_ok": language_ok(row["turns"], the new reply)}.
    return {}


if __name__ == "__main__":
    result = {r["conversation_id"]: last_turn(r) for r in ROWS}
    json.dump(result, open("next_turn.json", "w"), indent=1, ensure_ascii=False)
    for r in ROWS:
        out = result[r["conversation_id"]]
        was = language_ok(r["turns"], r["replies"][-1])
        print(r["conversation_id"], "v1", "ok " if was else "BAD", "v2", "ok " if out.get("language_ok") else "BAD",
              r["turns"][-1][:40], "->", (out.get("after") or "").replace("\n", " ")[:60])
