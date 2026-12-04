"""Choose 100 conversations to read: 20 on purpose (the most expensive, the slowest, those where a tool failed), then 80
at random from the rest.

  python review_sample.py
"""
import json
import random


def sample(rows: list[dict]) -> list[dict]:
    chosen: list[dict] = []
    taken: set[str] = set()

    def take(candidates: list[dict], n: int, why: str) -> None:
        for r in candidates:
            if len([c for c in chosen if c["why"] == why]) == n:
                break
            if r["conversation_id"] not in taken:
                chosen.append({"conversation_id": r["conversation_id"], "why": why})
                taken.add(r["conversation_id"])

    take(sorted(rows, key=lambda r: -r["input_tokens"]), 7, "expensive")
    take(sorted(rows, key=lambda r: -r["duration_ms"]), 7, "slow")
    take([r for r in sorted(rows, key=lambda r: r["conversation_id"]) if r["tool_errors"]], 6, "tool_error")
    rest = sorted(r["conversation_id"] for r in rows if r["conversation_id"] not in taken)
    chosen += [{"conversation_id": c, "why": "random"} for c in random.Random(42).sample(rest, 80)]
    return chosen


if __name__ == "__main__":
    rows = [json.loads(line) for line in open("dataset.jsonl")]
    chosen = sample(rows)
    with open("review.jsonl", "w") as f:
        for row in chosen:
            f.write(json.dumps(row) + "\n")
    print(len(chosen), "to review:", {w: sum(r["why"] == w for r in chosen) for w in ("expensive", "slow", "tool_error", "random")})
