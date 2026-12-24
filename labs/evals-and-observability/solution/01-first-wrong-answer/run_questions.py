"""Ask Ledgerline the ten questions in questions.jsonl and save what it said, and which tools it used, to answers.jsonl.

  python run_questions.py
"""
import json
import os
import tempfile

from ledgerline.agent import Ledgerline


def tools_used(messages: list[dict]) -> list[str]:
    """The names of the tools the model called, in order, from a conversation's messages."""
    return [c["function"]["name"] for m in messages if m["role"] == "assistant" for c in m.get("tool_calls") or []]


def main():
    questions = [json.loads(line) for line in open("questions.jsonl")]
    with open("answers.jsonl", "w") as out:
        for q in questions:
            os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")  # every question starts from the same books
            bot = Ledgerline()
            reply = bot.answer(q["id"], q["trader_id"], q["question"])
            row = {"id": q["id"], "question": q["question"], "reply": reply, "tools": tools_used(bot.conversations[q["id"]])}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(q["id"], row["tools"], reply[:70].replace("\n", " "))


if __name__ == "__main__":
    main()
