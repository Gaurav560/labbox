"""The reference answers for chapter 6, to compare the learner's files with. It has a reader of its own, so that a change in
the learner's spans.py cannot change what is right."""
import json
import random


def spans(path: str) -> list[dict]:
    out = []
    for line in open(path):
        for rs in json.loads(line)["resourceSpans"]:
            for ss in rs["scopeSpans"]:
                for s in ss["spans"]:
                    attributes = {a["key"]: next(iter(a["value"].values())) for a in s["attributes"]}
                    start, end = int(s["startTimeUnixNano"]), int(s["endTimeUnixNano"])
                    out.append({"name": s["name"], "start_ns": start, "end_ns": end, "duration_ms": (end - start) / 1e6, "attributes": attributes})
    return out


def messages(chat: dict) -> list[dict]:
    """Everything the model was given for this call, then what it answered."""
    return json.loads(chat["attributes"]["gen_ai.input.messages"]) + json.loads(chat["attributes"]["gen_ai.output.messages"])


def groups(path: str) -> dict[str, list[dict]]:
    by_conv: dict[str, list[dict]] = {}
    for s in spans(path):
        by_conv.setdefault(s["attributes"]["gen_ai.conversation.id"], []).append(s)
    return {cid: sorted(group, key=lambda s: s["start_ns"]) for cid, group in sorted(by_conv.items())}


def row(cid: str, group: list[dict]) -> dict:
    chats = [s for s in group if s["name"].startswith("chat ")]
    turns = [s for s in group if s["name"] == "invoke_agent ledgerline"]
    whole = messages(max(chats, key=lambda s: s["end_ns"]))
    results = [json.loads(m["content"]) for m in whole if m["role"] == "tool"]
    return {
        "conversation_id": cid,
        "trader_id": group[0]["attributes"]["ledgerline.trader_id"],
        "messages": whole,
        "tools": [s["attributes"]["gen_ai.tool.name"] for s in group if s["name"].startswith("execute_tool")],
        "retrieved": [sec["id"] for result in results for sec in result.get("sections", [])],
        "tool_errors": sum("error" in result for result in results),
        "turns": len(turns),
        "input_tokens": sum(int(s["attributes"]["gen_ai.usage.input_tokens"]) for s in chats),
        "output_tokens": sum(int(s["attributes"]["gen_ai.usage.output_tokens"]) for s in chats),
        "duration_ms": round(sum(s["duration_ms"] for s in turns), 1),
    }


def rows(path: str) -> list[dict]:
    return [row(cid, group) for cid, group in groups(path).items()]


def sample(rows: list[dict]) -> list[dict]:
    chosen: list[dict] = []

    def take(candidates: list[dict], n: int, why: str) -> None:
        taken = {c["conversation_id"] for c in chosen}
        free = [r["conversation_id"] for r in candidates if r["conversation_id"] not in taken]
        chosen.extend({"conversation_id": c, "why": why} for c in free[:n])

    take(sorted(rows, key=lambda r: -r["input_tokens"]), 7, "expensive")
    take(sorted(rows, key=lambda r: -r["duration_ms"]), 7, "slow")
    take([r for r in sorted(rows, key=lambda r: r["conversation_id"]) if r["tool_errors"]], 6, "tool_error")
    taken = {c["conversation_id"] for c in chosen}
    rest = sorted(r["conversation_id"] for r in rows if r["conversation_id"] not in taken)
    return chosen + [{"conversation_id": c, "why": "random"} for c in random.Random(42).sample(rest, 80)]
