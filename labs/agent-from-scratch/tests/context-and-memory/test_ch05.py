"""Chapter 5: trim() keeps the system message and the newest whole units within a budget; notes survive sessions."""
import copy
import json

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


def reason(context, msgs, got, want, budget):
    """Why got is not the conversation that should be sent, in words."""
    if not got or got[0] != msgs[0]:
        return "the system message comes first, always"
    if len(got) == 1:
        return "the newest unit is missing. Keep it even when it alone is over the budget: it holds the question"
    if got[1].get("role") == "tool":
        return "a tool result was kept without the assistant message that asked for it. Walk back unit by unit, not message by message"
    if got[1:] != msgs[len(msgs) - len(got) + 1:]:
        return ("the kept messages must be the newest ones, in their old order and without a hole: stop at the first unit that does "
                "not fit")
    if len(got) > len(want):
        return f"{sum(map(context.tokens, got))} tokens is too much. The system message counts towards the budget as well"
    return "one more unit would have fitted"


def test_trim_context(fake):
    def check():
        import context
        msgs = conversation()
        before = copy.deepcopy(msgs)
        for budget in (100000, *range(1200, 40, -7)):
            want = reference(context, msgs, budget)
            if want != reference(context, msgs, budget - 1):
                continue  # a unit fills this budget to the last token: both readings of "fits" are fine
            got = context.trim(msgs, budget)
            if msgs != before:
                return r.failed("trim_context", "trim() changed the list it was given. Build a new list instead: the agent keeps the "
                                "full conversation for the later steps.", f"{len(before)} messages in the old list", f"{len(msgs)} messages")
            if not isinstance(got, list):
                return r.failed("trim_context", "trim() returns a list of messages.", "a list", type(got).__name__)
            if got != want:
                return r.failed("trim_context", f"With a budget of {budget} tokens: {reason(context, msgs, got, want, budget)}.",
                                f"{len(want)} messages", f"{len(got)} messages")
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
        back = notes.remember(note)
        if notes.load() != [note]:
            return r.failed("notes_memory", "Saving the same note twice keeps it once.", [note], notes.load())
        if back != {"saved": note}:
            return r.failed("notes_memory", "remember() returns {\"saved\": note}, also when the note was there already: that is what the "
                            "model reads as the tool's result.", {"saved": note}, back)
        fake.reset()
        fake.script = scripted(Reply("Eight ropes are free, but not ROPE-07."))
        agent.run("Which ropes can we issue tomorrow?")
        system = fake.chat_requests[0]["messages"][0]["content"]
        if "Notes from earlier sessions:" not in system or f"- {note}" not in system:
            return r.failed("notes_memory", "The next session's system prompt should end with \"Notes from earlier sessions:\" and "
                            "a line \"- <note>\" per note.", f"- {note}", system[-160:])
        r.passed("notes_memory", "A new session started knowing that ROPE-07 must not be issued. Memory is a file and a prompt.")
    r.task("notes_memory", check)
