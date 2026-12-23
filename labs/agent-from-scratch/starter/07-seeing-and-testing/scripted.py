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
        # TODO (task scripted_tests): this always gives an empty answer. Keep what the agent sent (a copy: the agent goes on
        # TODO (task scripted_tests): adding to its list), then play the next reply of the script. When the script is over,
        # TODO (task scripted_tests): answer "(the script has ended)" every time.
        return text("")
