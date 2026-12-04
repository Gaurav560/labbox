"""Chapter 5: trim() keeps the system message and the newest whole units within a budget; notes survive sessions."""
import json
import os

import r
from conftest import Reply, scripted


def reference(context, messages, budget):
    system, groups = messages[0], context.units(messages[1:])
    used, kept = context.tokens(system), []
    for group in reversed(groups):
        size = sum(context.tokens(m) for m in group)
        if kept and used + size > budget:
            break
        kept.insert(0, group)
        used += size
    return [system] + [m for g in kept for m in g]


def conversation():
    call = {"id": "call_1", "type": "function", "function": {"name": "check_stock", "arguments": '{"kind": "rope", "date": "2026-12-05"}'}}
    msgs = [{"role": "system", "content": "You are Gearlog. " * 10}]
    for i in range(6):
        msgs.append({"role": "user", "content": f"question {i} " + "rope " * (10 + i * 3)})
        msgs.append({"role": "assistant", "content": None, "tool_calls": [call]})
        msgs.append({"role": "tool", "tool_call_id": "call_1", "content": json.dumps({"free": 8, "ids": [f"ROPE-{j:02d}" for j in range(3, 11)]})})
        msgs.append({"role": "assistant", "content": f"answer {i} " + "eight ropes " * 5})
    return msgs


def test_trim_context(fake):
    def check():
        import context
        msgs = conversation()
        for budget in (100000, 600, 350, 200, 60):
            got, want = context.trim(msgs, budget), reference(context, msgs, budget)
            if got != want:
                why = ("keep the system message first" if not got or got[0] != msgs[0] else
                       "a tool result must never be kept without the assistant message that asked for it" if got[1]["role"] == "tool" else
                       "keep the newest whole units that fit, and always the newest one")
                return r.failed("trim_context", f"With budget {budget}: {why}.", f"{len(want)} messages", f"{len(got)} messages")
        r.passed("trim_context", "The system message always stays, the newest turns fit the budget, and no tool result is cut "
                 "from the call that asked for it.")
    r.task("trim_context", check)


def test_notes_memory(fake):
    def check():
        import agent
        import notes
        if notes.system_prompt("Base.") != "Base.":
            return r.failed("notes_memory", "With no notes, system_prompt(base) returns base unchanged.")
        note = "ROPE-07 has a frayed sheath: do not issue it."
        fake.script = scripted(Reply.tool("remember", {"note": note}), Reply("Noted."))
        agent.run("Remember: ROPE-07 has a frayed sheath, do not issue it.")
        if notes.load() != [note]:
            return r.failed("notes_memory", "remember() should save the note in memory/notes.json.", [note], notes.load())
        notes.remember(note)
        if notes.load() != [note]:
            return r.failed("notes_memory", "Saving the same note twice keeps it once.", [note], notes.load())
        fake.reset()
        fake.script = scripted(Reply("Eight ropes are free, but not ROPE-07."))
        agent.run("Which ropes can we issue tomorrow?")
        system = fake.chat_requests[0]["messages"][0]["content"]
        if "Notes from earlier sessions:" not in system or f"- {note}" not in system:
            return r.failed("notes_memory", "The next session's system prompt should end with \"Notes from earlier sessions:\" and "
                            "a line \"- <note>\" per note.", f"- {note}", system[-160:])
        r.passed("notes_memory", "A new session started knowing that ROPE-07 must not be issued. Memory is a file and a prompt.")
    r.task("notes_memory", check)
