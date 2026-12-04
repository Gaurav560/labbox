"""One row per conversation, from the week's traces: what the trader asked, what Ledgerline answered, which tools it
used, what it read from the handbook, what it cost, and how long it took.

  python to_dataset.py /opt/ledgerline/traces/week_full.jsonl
"""
import json
import sys

import spans

PRICES = json.load(open("prices.json"))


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


if __name__ == "__main__":
    data = rows(sys.argv[1] if len(sys.argv) > 1 else "/opt/ledgerline/traces/week_full.jsonl")
    with open("dataset.jsonl", "w") as f:
        for row in data:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(len(data), "conversations")
