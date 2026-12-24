"""What a week of Ledgerline cost: every chat span priced from its token counts, per trace (one trader message).

  python costs.py /opt/ledgerline/traces/week_traces.jsonl
"""
import json
import sys

import spans

PRICES = json.load(open("prices.json"))


def span_cost(attrs: dict) -> float:
    """The US dollar cost of one chat span."""
    # TODO (task cost_per_conversation): price this one model call from its token counts and its model's two prices.
    return 0.0


def main(path: str) -> dict:
    # TODO (task cost_per_conversation): the week's bill. Which spans cost money, and which of them belong to one message?
    # TODO (task cost_per_conversation): Return the five keys of the lesson's table, and write them to costs.json.
    return {}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_traces.jsonl"), indent=1))
