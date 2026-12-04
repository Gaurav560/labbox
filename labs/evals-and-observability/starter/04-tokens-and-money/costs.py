"""What a week of Ledgerline cost: every chat span priced from its token counts, per trace (one trader message).

  python costs.py /opt/ledgerline/traces/week_traces.jsonl
"""
import json
import sys

import spans

PRICES = json.load(open("prices.json"))


def span_cost(attrs: dict) -> float:
    """The US dollar cost of one chat span."""
    # TODO (task cost_per_conversation): price = PRICES[gen_ai.request.model]; input tokens times price["input"] plus output
    # TODO (task cost_per_conversation): tokens times price["output"], per million tokens.
    return 0.0


def main(path: str) -> dict:
    # TODO (task cost_per_conversation): add up span_cost over the chat spans of each trace, then write costs.json with
    # TODO (task cost_per_conversation): "turns" (the number of traces), "total_usd", "mean_usd_per_turn" (rounded to 8
    # TODO (task cost_per_conversation): places), "tokens" ({"input": ..., "output": ...} over the week) and "top5": the five
    # TODO (task cost_per_conversation): most expensive trace ids, most expensive first.
    return {}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_traces.jsonl"), indent=1))
