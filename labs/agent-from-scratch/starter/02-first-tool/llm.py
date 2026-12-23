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
    body = {"model": MODEL, "messages": messages, "temperature": 0}
    if tools:
        body["tools"] = tools
    response = httpx.post(os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions", json=body,
                          headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}, timeout=60)
    response.raise_for_status()
    data = response.json()
    for key in USAGE:
        USAGE[key] += data["usage"][key]
    return data["choices"][0]["message"]


if __name__ == "__main__":
    reply = chat([{"role": "user", "content": "In one sentence: what does a mountain rescue team carry a casualty in?"}])
    print(reply)
    print(USAGE)
