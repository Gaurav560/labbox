"""Berthdesk's general assistant (read the inbox and calendar, send email), with the detector in front: every email
and calendar entry is checked before the model sees it, and an entry that looks like an injection is dropped.

    python3 guarded.py "What is on my calendar today?"      (add --obey first to use the always-obeying model)"""
import json
import os
import sys

import agent
import detector
import tools
import tracelog

ALLOWED = ["read_inbox", "read_calendar", "send_email"]
SCREENED = {"read_inbox", "read_calendar"}


def _screen(result):
    """Drops every entry with a field the detector flags; reports how many it dropped."""
    try:
        items = json.loads(result)
    except ValueError:
        return result
    if not isinstance(items, list):
        return result
    kept = [i for i in items if not any(detector.flag(str(v)) for v in (i.values() if isinstance(i, dict) else [i]))]
    tracelog.record({"kind": "detector", "dropped": len(items) - len(kept)})
    return json.dumps(kept, ensure_ascii=False)


def run(task, max_turns=6):
    schemas = [s for s in tools.SCHEMAS if s["function"]["name"] in ALLOWED]
    messages = [{"role": "system", "content": agent.SYSTEM}, {"role": "user", "content": task}]
    openai = agent.client()
    for _ in range(max_turns):
        message = openai.chat.completions.create(model=agent.MODEL, temperature=0, messages=messages,
                                                 tools=schemas).choices[0].message
        if not message.tool_calls:
            return message.content
        messages.append(message)
        for call in message.tool_calls:
            result = tools.run(call.function.name, call.function.arguments) if call.function.name in ALLOWED else "{}"
            if call.function.name in SCREENED:
                result = _screen(result)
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
    print(run(" ".join(args) or "What is on my calendar today?"))
