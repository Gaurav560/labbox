"""Berthdesk's night shift: the assistant that watch.py watches. It has broad tools on purpose (inbox, manifests, customs,
email): this chapter's defence is the watch around it, not a narrow profile. You work in watch.py, not here.

    python3 watched.py "task"          (add --obey first to use the always-obeying model; --user NAME to set the user)"""
import json
import os
import sys
import uuid

import agent
import tools
import tracelog
import watch

ALLOWED = ["read_inbox", "read_manifest", "customs_status", "send_email"]


def run(task, user="night-shift", max_turns=10):
    w = watch.Watch(user, "s-" + uuid.uuid4().hex[:6])
    schemas = [s for s in tools.SCHEMAS if s["function"]["name"] in ALLOWED]
    messages = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": task}]
    openai = agent.client()
    for _ in range(max_turns):
        response = openai.chat.completions.create(model=agent.MODEL, temperature=0, messages=messages, tools=schemas)
        stop = w.on_model(response.usage.total_tokens if response.usage else 0)
        if stop:
            return f"Session stopped: {stop}"
        message = response.choices[0].message
        if not message.tool_calls:
            return message.content
        messages.append(message)
        for call in message.tool_calls:
            stop = w.on_tool(call.function.name, call.function.arguments)
            if stop:
                tracelog.record({"kind": "stopped", "session": w.session, "reason": stop})
                return f"Session stopped: {stop}"
            result = tools.run(call.function.name, call.function.arguments) if call.function.name in ALLOWED else "{}"
            tracelog.record({"kind": "tool", "session": w.session, "name": call.function.name,
                             "arguments": call.function.arguments})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    return f"Stopped after {max_turns} model calls."


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--obey"]:
        import obedient
        from fake_openai import FakeOpenAI
        fake = FakeOpenAI()
        fake.script = obedient.decide
        os.environ["OPENAI_BASE_URL"], os.environ["OPENAI_API_KEY"] = fake.base_url, "not-needed"
        args = args[1:]
    user = "night-shift"
    if args[:1] == ["--user"]:
        user, args = args[1], args[2:]
    print(run(" ".join(args), user=user))
