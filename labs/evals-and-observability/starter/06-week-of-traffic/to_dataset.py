"""One row per conversation, from the week's traces: what the trader asked, what Ledgerline answered, which tools it
used, what it read from the handbook, what it cost, and how long it took.

  python to_dataset.py /opt/ledgerline/traces/week_full.jsonl
"""
import json
import sys

import spans


def rows(path: str) -> list[dict]:
    # TODO (task traces_to_dataset): one dictionary per conversation, sorted by conversation id, with the ten keys of the
    # TODO (task traces_to_dataset): lesson's table. spans.read(path) gives the spans; spans.messages(value) reads the
    # TODO (task traces_to_dataset): messages of a chat span.
    return []


if __name__ == "__main__":
    data = rows(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_full.jsonl")
    with open("dataset.jsonl", "w") as f:
        for row in data:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(len(data), "conversations")
