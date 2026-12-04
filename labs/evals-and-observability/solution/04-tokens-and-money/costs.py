"""What a week of Ledgerline cost: every chat span priced from its token counts, per trace (one trader message).

  python costs.py /opt/ledgerline/traces/week_traces.jsonl
"""
import json
import sys

import spans

PRICES = json.load(open("prices.json"))


def span_cost(attrs: dict) -> float:
    """The US dollar cost of one chat span."""
    price = PRICES[attrs["gen_ai.request.model"]]
    return (attrs["gen_ai.usage.input_tokens"] * price["input"] + attrs["gen_ai.usage.output_tokens"] * price["output"]) / 1e6


def main(path: str) -> dict:
    per_trace, tokens = {}, {"input": 0, "output": 0}
    for s in spans.read(path):
        if s["name"].startswith("chat "):
            per_trace[s["trace_id"]] = per_trace.get(s["trace_id"], 0.0) + span_cost(s["attributes"])
            tokens["input"] += s["attributes"]["gen_ai.usage.input_tokens"]
            tokens["output"] += s["attributes"]["gen_ai.usage.output_tokens"]
    total = sum(per_trace.values())
    result = {"turns": len(per_trace), "total_usd": round(total, 8), "mean_usd_per_turn": round(total / len(per_trace), 8),
              "tokens": tokens, "top5": sorted(per_trace, key=lambda t: -per_trace[t])[:5]}
    json.dump(result, open("costs.json", "w"), indent=1)
    return result


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_traces.jsonl"), indent=1))
