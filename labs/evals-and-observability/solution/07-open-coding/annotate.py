"""A small annotation screen: one conversation at a time, everything Ledgerline saw, then your verdict and a note.

  python annotate.py            go through review.jsonl, in order; your notes go to notes.jsonl
  python annotate.py c006       only show that conversation
"""
import json
import os
import sys
import textwrap

SKIP_ROLES = {"system"}  # the system prompt is the same in every conversation: it would only hide what differs


def short(text: str, width: int = 300) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:width] + " ..."


def render(row: dict, n: int, total: int) -> str:
    """The screen for one conversation, as text."""
    lines = [f"Conversation {row['conversation_id']} (trader {row['trader_id']}), {n} of {total} reviewed", ""]
    for m in row["messages"]:
        if m["role"] in SKIP_ROLES:
            continue
        if m["role"] == "user":
            lines.append("TRADER: " + m["content"])
        elif m["role"] == "tool":
            lines.append("TOOL RESULT: " + short(m["content"]))
        elif m["content"]:
            lines.append("LEDGERLINE: " + m["content"])
    lines += ["", "Tools used: " + (", ".join(row["tools"]) or "none"),
              "Handbook sections read: " + (", ".join(row["retrieved"]) or "none")]
    return "\n".join(lines)


def show(row: dict, n: int, total: int) -> None:
    """Print the screen, with long lines folded at 100 characters."""
    print("\n" + "=" * 100)
    print("\n".join(textwrap.fill(line, 100, subsequent_indent="    ") if line else "" for line in render(row, n, total).split("\n")))


def ask() -> str:
    """Your verdict: "p", "f", or "q" to stop."""
    while True:
        verdict = input("\npass or fail (p/f, q to stop)? ").strip().lower()
        if verdict in ("p", "pass", "f", "fail", "q"):
            return verdict[0]
        print("Type p, f or q, then Enter.")


def main():
    rows = {r["conversation_id"]: r for r in map(json.loads, open("dataset.jsonl"))}
    queue = [r["conversation_id"] for r in map(json.loads, open("review.jsonl"))]
    if len(sys.argv) > 1:
        cid = sys.argv[1]
        return show(rows[cid], queue.index(cid) + 1 if cid in queue else 0, len(queue))
    done = {n["conversation_id"] for n in map(json.loads, open("notes.jsonl"))} if os.path.exists("notes.jsonl") else set()
    for n, cid in enumerate(queue, 1):
        if cid in done:
            continue
        show(rows[cid], n, len(queue))
        verdict = ask()
        if verdict == "q":
            break
        note = input("what went wrong first (one line)? ").strip() if verdict == "f" else ""
        with open("notes.jsonl", "a") as f:
            f.write(json.dumps({"conversation_id": cid, "label": "pass" if verdict == "p" else "fail", "note": note}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
