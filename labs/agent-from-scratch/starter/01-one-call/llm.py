"""One function between Gearlog and the model: send the conversation, get the model's next message back.
No SDK: a plain HTTPS POST to the chat completions endpoint, the way every SDK does it underneath.
LabBox sets OPENAI_BASE_URL (the lab's AI gateway) and OPENAI_API_KEY (a key that only works there).

  python llm.py
"""
import os

import httpx

MODEL = "ai-chat"  # the gateway's name for the model (gpt-4o-mini)
USAGE = {"prompt_tokens": 0, "completion_tokens": 0}  # tokens used since the program started


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    # TODO (task first_call): build the body {"model": MODEL, "messages": messages, "temperature": 0}, and add "tools"
    # TODO (task first_call): when tools are given. POST it as JSON with httpx to OPENAI_BASE_URL + "/chat/completions",
    # TODO (task first_call): with the header Authorization: "Bearer " + OPENAI_API_KEY and a 60 second timeout. Raise on
    # TODO (task first_call): an HTTP error, add the reply's "usage" counts to USAGE, and return choices[0]["message"].
    return {"role": "assistant", "content": ""}


if __name__ == "__main__":
    reply = chat([{"role": "user", "content": "In one sentence: what does a mountain rescue team carry a casualty in?"}])
    print(reply)
    print(USAGE)
