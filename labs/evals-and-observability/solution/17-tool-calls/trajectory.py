"""Did Ledgerline call the right tools, with the right arguments? Its recorded tool calls against expected ones, in four
modes. An expected call names a tool and only the arguments that must match (others may be anything).

  python trajectory.py
"""
import json

ROWS = {r["conversation_id"]: r for r in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl"))}
EXPECTED = json.load(open("/opt/ledgerline/agents/trajectories.json"))


def calls(row: dict) -> list[dict]:
    """The tool calls of a conversation, in order: [{"name", "args"}]."""
    return [{"name": c["function"]["name"], "args": json.loads(c["function"]["arguments"] or "{}")}
            for m in row["messages"] if m["role"] == "assistant" for c in m.get("tool_calls") or []]


def same(call: dict, expected: dict) -> bool:
    """The same tool, and every argument the expected call names has the expected value."""
    return call["name"] == expected["name"] and all(call["args"].get(k) == v for k, v in expected["args"].items())


def pairs(actual: list[dict], expected: list[dict]) -> int:
    """How many actual calls find an expected call of their own. The order is ignored, each expected call is used once."""
    if not actual:
        return 0
    first, others = actual[0], actual[1:]
    tries = [1 + pairs(others, expected[:i] + expected[i + 1:])  # try every partner that fits, and keep the best
             for i, e in enumerate(expected) if same(first, e) and e not in expected[:i]]
    return max(tries) if tries else pairs(others, expected)


def match(actual: list[dict], expected: list[dict], mode: str) -> bool:
    if mode == "strict":
        return len(actual) == len(expected) and all(same(a, e) for a, e in zip(actual, expected))
    if mode == "unordered":
        return pairs(actual, expected) == len(actual) == len(expected)
    if mode == "subset":
        return pairs(actual, expected) == len(actual)
    if mode == "superset":
        return pairs(actual, expected) == len(expected)
    raise ValueError(mode)


if __name__ == "__main__":
    result = {cid: {mode: match(calls(ROWS[cid]), e["expected"], mode) for mode in ("strict", "unordered", "subset", "superset")}
              for cid, e in EXPECTED.items()}
    json.dump(result, open("trajectories.json", "w"), indent=1)
    for cid, modes in result.items():
        print(cid, [t["name"] for t in calls(ROWS[cid])], " ".join(f"{m}={'Y' if ok else '-'}" for m, ok in modes.items()))
