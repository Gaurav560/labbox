"""A scripted model for tests: you write its replies in advance, so a test runs with no network and no cost, and gives
the same result every time. It replaces llm.chat (same arguments, same kind of reply).
"""
import json


def text(content: str) -> dict:
    """A reply that answers."""
    return {"role": "assistant", "content": content}


def call(name: str, **args) -> dict:
    """A reply that asks for one tool."""
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": f"call_{name}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


class ScriptedModel:
    def __init__(self, replies: list[dict]):
        self.replies = list(replies)
        self.requests: list[list[dict]] = []  # the messages of every call, in order

    def __call__(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        # TODO (task scripted_tests): keep a copy of messages (a new list) in self.requests, then return the next reply
        # TODO (task scripted_tests): from self.replies (the first one left); when none are left, return
        # TODO (task scripted_tests): text("(the script has ended)").
        return text("")
