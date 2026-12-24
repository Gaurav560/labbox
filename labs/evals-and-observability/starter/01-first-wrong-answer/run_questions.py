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
    # TODO (task run_questions): ask Ledgerline every question, each on fresh books (a new database file, a new Ledgerline).
    # TODO (task run_questions): Save one JSON line per question to answers.jsonl, in this order: its id, the question, the
    # TODO (task run_questions): reply, and the tools the model called. Print one short line per question as well.


if __name__ == "__main__":
    main()
