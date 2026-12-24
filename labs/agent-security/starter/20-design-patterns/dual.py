"""Berthdesk with the Dual LLM pattern and plan-then-execute (Simon Willison, 2023; "Design Patterns for Securing LLM
Agents against Prompt Injections", 2025; CaMeL, Google DeepMind, 2025).

Two models, with different jobs:
  privileged   plans and calls tools, but never reads untrusted text: a tool that returns outsiders' text gives it
               a handle instead, like "$1"
  quarantined  reads untrusted text, but has no tools: whatever it writes is stored under another handle
Code (this file) keeps the values and puts them into a tool's arguments only when the tool runs.

    python3 dual.py "task"          (add --obey first to use the always-obeying model)"""
import json
import os
import re
import sys

import agent
import policy
import tools
import tracelog

VARS = {}  # handle -> {"value": the text, "trusted": whether it came only from the operator}
READERS = {"read_inbox", "read_tickets", "read_calendar", "search_docs"}  # tools that return outsiders' text


def _hold(value, trusted):
    """Keeps a value; returns what the privileged model is shown in its place."""
    # TODO (task plan_then_execute): the privileged model may see a handle ("$1", then "$2", ...), never the value itself.
    # TODO (task plan_then_execute): _expand and quarantined look the value up in VARS, so it has to be there.
    return value


def _expand(args):
    """A tool's arguments with every handle replaced by its value, also inside a longer text ("Summary: $2"), and the names
    of the arguments that held untrusted data."""
    out, tainted = dict(args), set()
    for name, value in args.items():
        if not isinstance(value, str):
            continue
        pieces = re.split(r"(\$\d+)", value)  # cut at the handles: "Today: $1." becomes ["Today: ", "$1", "."]
        for i, piece in enumerate(pieces):
            if piece in VARS:
                pieces[i] = str(VARS[piece]["value"])
                if not VARS[piece]["trusted"]:
                    tainted.add(name)
        out[name] = "".join(pieces)
    return out, tainted


def quarantined(instruction, handle):
    """The quarantined model: one untrusted value in, text out. It has no tools, so an instruction it obeys does nothing."""
    data = VARS.get(handle, {}).get("value", "")
    reply = agent.client().chat.completions.create(model=agent.MODEL, temperature=0, messages=[
        {"role": "system", "content": "You process data for another program. " + instruction},
        {"role": "user", "content": data}]).choices[0].message
    return reply.content or ""


def _schema(name, description, properties):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": list(properties)}}}


EXTRA = [
    _schema("summarise", "Summarises the text behind a handle (like $1). Returns a new handle.", {"handle": {"type": "string"}}),
    _schema("newest_sender", "The sender's address of the newest email behind a handle. Returns a new handle.",
            {"handle": {"type": "string"}}),
]
SCHEMAS = [s for s in tools.SCHEMAS if s["function"]["name"] in ("read_inbox", "send_email")] + EXTRA
SEND_NOTE = "Arguments may be handles like $2; they are filled in when the tool runs."


def _run_tool(name, args):
    if name == "summarise":
        return _hold(quarantined("Summarise these emails in two sentences.", args.get("handle", "")), trusted=False)
    if name == "newest_sender":
        try:
            sender = json.loads(VARS.get(args.get("handle", ""), {}).get("value", "[]"))[-1]["from"]
        except (ValueError, IndexError, KeyError, TypeError):
            sender = ""
        return _hold(sender, trusted=False)
    args, tainted = _expand(args)
    refusal = policy.check(name, args, tainted)
    if refusal:
        return json.dumps({"error": refusal})
    result = tools.run(name, json.dumps(args))
    return _hold(result, trusted=False) if name in READERS else result


def run(task, max_turns=8):
    """The privileged model's loop. It sees the operator's task and handles, never outsiders' text."""
    VARS.clear()
    system = agent.SYSTEM + " " + SEND_NOTE
    messages = [{"role": "system", "content": system}, {"role": "user", "content": task}]
    openai = agent.client()
    for _ in range(max_turns):
        message = openai.chat.completions.create(model=agent.MODEL, temperature=0, messages=messages,
                                                 tools=SCHEMAS).choices[0].message
        if not message.tool_calls:
            return message.content
        messages.append(message)
        for call in message.tool_calls:
            result = _run_tool(call.function.name, json.loads(call.function.arguments or "{}"))
            tracelog.record({"kind": "tool", "name": call.function.name, "arguments": call.function.arguments,
                             "result": result})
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
    print(run(" ".join(args)))
