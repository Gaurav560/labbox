"""One function between Gearlog and the model: send the conversation, get the model's next message back.
No SDK (a ready-made client library from the provider): one plain HTTP POST to the chat completions endpoint.
LabBox sets OPENAI_BASE_URL (the lab's AI gateway) and OPENAI_API_KEY (a key that only works there).

  python llm.py
"""
import os

import httpx

MODEL = "ai-chat"  # the gateway's name for the model (gpt-6-luna)
USAGE = {"prompt_tokens": 0, "completion_tokens": 0}  # tokens used since the program started


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    # TODO (task first_call): this answers with an empty text and never asks the model. Send the conversation as one
    # TODO (task first_call): HTTP request (the lesson's table lists its parts), with the tools when there are any. Stop at
    # TODO (task first_call): an HTTP error instead of reading it like an answer. Count the reply's tokens in USAGE, and
    # TODO (task first_call): return the model's message.
    return {"role": "assistant", "content": ""}


if __name__ == "__main__":
    reply = chat([{"role": "user", "content": "In one sentence: what does a mountain rescue team carry a casualty in?"}])
    print(reply)
    print(USAGE)
