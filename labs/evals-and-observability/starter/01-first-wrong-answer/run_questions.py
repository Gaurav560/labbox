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
    # TODO (task run_questions): for each question, give Ledgerline a fresh database (os.environ["LEDGERLINE_DB"] =
    # TODO (task run_questions): tempfile.mktemp(suffix=".db")) and a fresh Ledgerline(); ask it with bot.answer(q["id"],
    # TODO (task run_questions): q["trader_id"], q["question"]); write one JSON line per question to answers.jsonl with
    # TODO (task run_questions): "id", "question", "reply" and "tools" (tools_used(bot.conversations[q["id"]])).


if __name__ == "__main__":
    main()
