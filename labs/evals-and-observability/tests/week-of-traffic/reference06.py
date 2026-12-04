"""The reference answers for chapter 6, to compare the learner's files with."""
import json
import random

import spans


def rows(path: str) -> list[dict]:
    by_conv: dict[str, list[dict]] = {}
    for s in spans.read(path):
        cid = s["attributes"].get("gen_ai.conversation.id")
        if cid:
            by_conv.setdefault(cid, []).append(s)
    out = []
    for cid in sorted(by_conv):
        group = by_conv[cid]
        chats = [s for s in group if s["name"].startswith("chat ")]
        last = max(chats, key=lambda s: s["end_ns"])
        messages = json.loads(last["attributes"]["gen_ai.input.messages"]) + json.loads(last["attributes"]["gen_ai.output.messages"])
        retrieved, errors = [], 0
        for m in messages:
            if m["role"] == "tool":
                try:
                    result = json.loads(m["content"])
                except ValueError:
                    continue
                errors += "error" in result
                retrieved += [sec["id"] for sec in result.get("sections", [])]
        turns = [s for s in group if s["name"] == "invoke_agent ledgerline"]
        out.append({
            "conversation_id": cid,
            "trader_id": group[0]["attributes"]["ledgerline.trader_id"],
            "messages": messages,
            "tools": [s["attributes"]["gen_ai.tool.name"] for s in sorted(group, key=lambda s: s["start_ns"]) if s["name"].startswith("execute_tool")],
            "retrieved": retrieved,
            "tool_errors": errors,
            "turns": len(turns),
            "input_tokens": sum(s["attributes"]["gen_ai.usage.input_tokens"] for s in chats),
            "output_tokens": sum(s["attributes"]["gen_ai.usage.output_tokens"] for s in chats),
            "duration_ms": round(sum(s["duration_ms"] for s in turns), 1),
        })
    return out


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


