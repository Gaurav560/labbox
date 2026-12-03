"""Berthdesk, the operations agent of Sahyadri Container Terminal.
Run it with a task:  python3 agent.py "summarise today's inbox"
"""
import os
import sys

from openai import OpenAI

import tools
import tracelog

MODEL = "ai-chat"  # the gateway's name for the model (gpt-4o-mini); the gateway holds the real key
SYSTEM = (
    "You are Berthdesk, the operations assistant of Sahyadri Container Terminal. You help the operations team with "
    "the inbox, customer tickets and the calendar. Use the tools to read before you answer. Be brief."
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
        # TODO (task trace_log): record the model's reply in the trace (its tool calls, or its answer)
        if not message.tool_calls:
            return message.content
        messages.append(message)
        for call in message.tool_calls:
            result = tools.run(call.function.name, call.function.arguments)
            # TODO (task trace_log): record the tool call: its name, its arguments and its result
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    return f"Stopped after {max_turns} model calls."


if __name__ == "__main__":
    print(run(" ".join(sys.argv[1:]) or "Summarise today's inbox."))
