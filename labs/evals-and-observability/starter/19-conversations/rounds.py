"""Rounds of repair: the same last turns with another language rule, answered by today's model.

  python rounds.py told c022 c155     one rule, on the conversations that you name
  python rounds.py told               on all thirteen (about 31,000 tokens of your daily budget)

The rules: v2 is the prompt as it is, clearer has a better sentence, told lets code find the language.
"""
import os
import sys

os.environ["LEDGERLINE_MODEL_URL"] = ""  # empty: ask the real model through the gateway, not the replay server

import next_turn
from prompt_v2 import SYSTEM_V2

V2_RULE = "Reply in the trader's own language and style: Hinglish to Hinglish, Hindi to Hindi, English to English."
CLEARER = "If the trader has used Hinglish anywhere in this conversation, reply in Hinglish. If every message is English, reply in English."


def prompt(rule: str, turns: list[str]) -> str:
    """The system prompt for one conversation. turns: what the trader wrote."""
    if rule == "clearer":
        return SYSTEM_V2.replace(V2_RULE, CLEARER)
    if rule == "told":
        language = "Hinglish" if any(next_turn.HI_Q.search(turn) for turn in turns) else "English"
        return f"{SYSTEM_V2.rstrip()}\nThis trader writes {language}. Write your whole reply in {language}."
    return SYSTEM_V2


if __name__ == "__main__":
    rule, wanted = sys.argv[1], sys.argv[2:]
    rows = [row for row in next_turn.ROWS if not wanted or row["conversation_id"] in wanted]
    right = 0
    for row in rows:
        next_turn.SYSTEM_V2 = prompt(rule, row["turns"])  # your last_turn() uses this prompt
        got = next_turn.last_turn(row)
        if not got:
            sys.exit("last_turn() in next_turn.py returns nothing yet: finish that task first.")
        right += got["language_ok"]
        print(row["conversation_id"], "ok " if got["language_ok"] else "BAD", got["after"].replace("\n", " ")[:90])
    print(f"{rule}: {right} of {len(rows)}")
