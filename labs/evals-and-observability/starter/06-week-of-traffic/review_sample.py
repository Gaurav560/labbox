"""Choose 100 conversations to read: 20 on purpose (the most expensive, the slowest, those where a tool failed), then 80
at random from the rest.

  python review_sample.py
"""
import json
import random


def sample(rows: list[dict]) -> list[dict]:
    # TODO (task review_sample): targeted first, never the same conversation twice: the 7 with the most input_tokens, then
    # TODO (task review_sample): the 7 slowest (duration_ms) not already chosen, then the first 6 (by conversation id) with
    # TODO (task review_sample): tool_errors, not already chosen. Then 80 more with random.Random(42).sample(rest, 80),
    # TODO (task review_sample): where rest is the other conversation ids, sorted. Return [{"conversation_id", "why"}]
    # TODO (task review_sample): with why "expensive", "slow", "tool_error" or "random", in that order.
    return []


if __name__ == "__main__":
    rows = [json.loads(line) for line in open("dataset.jsonl")]
    chosen = sample(rows)
    with open("review.jsonl", "w") as f:
        for row in chosen:
            f.write(json.dumps(row) + "\n")
    print(len(chosen), "to review:", {w: sum(r["why"] == w for r in chosen) for w in ("expensive", "slow", "tool_error", "random")})
