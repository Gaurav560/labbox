"""A small annotation screen: one conversation at a time, everything Ledgerline saw, then your verdict and a note.

  python annotate.py            go through review.jsonl, in order; your notes go to notes.jsonl
"""
import json
import os
import textwrap

SKIP_ROLES = {"system"}  # the system prompt is the same in every conversation: it would only hide what differs


def short(text: str, width: int = 300) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:width] + " ..."


def render(row: dict, n: int, total: int) -> str:
    """The screen for one conversation, as text."""
    # TODO (task annotation_screen): a first line "Conversation {id} (trader {trader_id}), {n} of {total} reviewed"; then
    # TODO (task annotation_screen): for each message except the system prompt: "TRADER: " + its text for a user message,
    # TODO (task annotation_screen): "TOOL RESULT: " + short(text) for a tool message, "LEDGERLINE: " + the text for an
    # TODO (task annotation_screen): assistant message that has text; then a line "Tools used: " + the tools joined with
    # TODO (task annotation_screen): ", " (or "none") and a line "Handbook sections read: " + row["retrieved"] joined (or "none").
    return ""


def main():
    rows = {r["conversation_id"]: r for r in map(json.loads, open("dataset.jsonl"))}
    queue = [r["conversation_id"] for r in map(json.loads, open("review.jsonl"))]
    done = {n["conversation_id"] for n in map(json.loads, open("notes.jsonl"))} if os.path.exists("notes.jsonl") else set()
    for n, cid in enumerate(queue, 1):
        if cid in done:
            continue
        print("\n" + "=" * 100)
        print("\n".join(textwrap.fill(line, 100, subsequent_indent="    ") if line else "" for line in render(rows[cid], n, len(queue)).split("\n")))
        verdict = input("\npass or fail (p/f, q to stop)? ").strip().lower()
        if verdict == "q":
            break
        note = input("what went wrong first (one line, empty if it passed)? ").strip()
        with open("notes.jsonl", "a") as f:
            f.write(json.dumps({"conversation_id": cid, "label": "pass" if verdict == "p" else "fail", "note": note}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
