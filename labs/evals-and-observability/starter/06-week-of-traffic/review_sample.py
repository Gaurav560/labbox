"""Choose 100 conversations to read: 20 on purpose (the most expensive, the slowest, those where a tool failed), then 80
at random from the rest.

  python review_sample.py
"""
import json
import random


def sample(rows: list[dict]) -> list[dict]:
    # TODO (task review_sample): the 100 conversations to read, as {"conversation_id", "why"}, none of them twice: first the
    # TODO (task review_sample): three groups on purpose (7 "expensive", 7 "slow", 6 "tool_error"), then 80 "random" ones.
    return []


if __name__ == "__main__":
    rows = [json.loads(line) for line in open("dataset.jsonl")]
    chosen = sample(rows)
    with open("review.jsonl", "w") as f:
        for row in chosen:
            f.write(json.dumps(row) + "\n")
    print(len(chosen), "to review:", {w: sum(r["why"] == w for r in chosen) for w in ("expensive", "slow", "tool_error", "random")})
