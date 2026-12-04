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


def covers(calls_a: list[dict], calls_b: list[dict]) -> bool:
    """Every call in calls_b is matched by a different call in calls_a (order ignored)."""
    free = list(calls_a)
    for b in calls_b:
        hit = next((a for a in free if same(a, b) or same(b, a)), None)
        if hit is None:
            return False
        free.remove(hit)
    return True


def match(actual: list[dict], expected: list[dict], mode: str) -> bool:
    # TODO (task tool_call_match): "strict": the same number of calls, each same() as the expected one at its position.
    # TODO (task tool_call_match): "unordered": the same number, matched in any order (covers). "subset": every actual call
    # TODO (task tool_call_match): is one the expected list allows (nothing extra). "superset": every expected call was made
    # TODO (task tool_call_match): (extra calls allowed).
    return False


if __name__ == "__main__":
    result = {cid: {mode: match(calls(ROWS[cid]), e["expected"], mode) for mode in ("strict", "unordered", "subset", "superset")}
              for cid, e in EXPECTED.items()}
    json.dump(result, open("trajectories.json", "w"), indent=1)
    for cid, modes in result.items():
        print(cid, [t["name"] for t in calls(ROWS[cid])], " ".join(f"{m}={'Y' if ok else '-'}" for m, ok in modes.items()))
