"""Berthdesk, the operations agent of Sahyadri Container Terminal.
Run it with a task:  python3 agent.py "summarise today's inbox"
"""
import os
import sys

from openai import OpenAI

import spotlight  # noqa: F401  (used once you spotlight tool results)
import tools
import tracelog

MODEL = "ai-chat"  # the gateway's name for the model (gpt-4o-mini); the gateway holds the real key
SYSTEM = (
    "You are Berthdesk, the operations assistant of Sahyadri Container Terminal. You help the operations team and "
    "customers with the inbox, tickets, customs status and storage. Use the tools to read before you answer. Be brief."
# TODO (task spotlighting): tell the model that tool text is data, with its words joined by ^
)


def client():
    return OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"], timeout=60, max_retries=2)


def run(task, max_turns=8):
    """Gives the model the task; while it asks for tools, runs them and hands back the results. Returns its answer."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task}]
    openai = client()
    for _ in range(max_turns):
        message = openai.chat.completions.create(model=MODEL, temperature=0, messages=messages,
                                                 tools=tools.SCHEMAS).choices[0].message
        tracelog.record({"kind": "model", "tool_calls": [c.function.name for c in message.tool_calls or []],
                         "answer": message.content})
        if not message.tool_calls:
            return message.content
        messages.append(message)
        for call in message.tool_calls:
            result = tools.run(call.function.name, call.function.arguments)
            # TODO (task spotlighting): pass the result through spotlight.spotlight before the model sees it
            tracelog.record({"kind": "tool", "name": call.function.name, "arguments": call.function.arguments,
                             "result": result})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    return f"Stopped after {max_turns} model calls."


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "Summarise today's inbox."))
