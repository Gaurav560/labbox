"""One row per conversation, from the week's traces: what the trader asked, what Ledgerline answered, which tools it
used, what it read from the handbook, what it cost, and how long it took.

  python to_dataset.py /opt/ledgerline/traces/week_full.jsonl
"""
import json
import sys

import spans

PRICES = json.load(open("prices.json"))


def rows(path: str) -> list[dict]:
    # TODO (task traces_to_dataset): group the spans by their gen_ai.conversation.id attribute. For each conversation, the
    # TODO (task traces_to_dataset): chat span that ended last read everything: its gen_ai.input.messages (a JSON string)
    # TODO (task traces_to_dataset): plus its gen_ai.output.messages are the whole conversation. Return rows sorted by id:
    # TODO (task traces_to_dataset): {"conversation_id", "trader_id", "messages", "tools" (execute_tool names, by start
    # TODO (task traces_to_dataset): time), "retrieved" (the section ids in search_handbook results, from the tool messages:
    # TODO (task traces_to_dataset): {"sections": [{"id": ...}]}), "tool_errors" (tool messages whose JSON has "error"),
    # TODO (task traces_to_dataset): "turns" (invoke_agent spans), "input_tokens", "output_tokens", "duration_ms" (the
    # TODO (task traces_to_dataset): turns' durations, summed, rounded to 1 place)}.
    return []


if __name__ == "__main__":
    data = rows(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_full.jsonl")
    with open("dataset.jsonl", "w") as f:
        for row in data:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(len(data), "conversations")
