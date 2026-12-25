"""Chapter 5: trim() sends the system message, the question and the newest whole units within a budget; notes survive sessions."""
import copy
import json
import subprocess
import sys

import r
from conftest import Reply, scripted

FILES = ("context", "notes", "agent")  # the learner's files, loaded before the check begins

SYSTEM = {"role": "system", "content": "You are Gearlog. " * 10}
HEADING = "Notes from earlier sessions:"


def user(text):
    return {"role": "user", "content": text}


def stock(*days):
    """One unit: the model asks for the ropes of these days, and each call gets its result."""
    calls = [{"id": f"call_{d}", "type": "function", "function": {
        "name": "check_stock", "arguments": json.dumps({"kind": "rope", "date": f"2026-12-{d:02d}"})}} for d in days]
    return [{"role": "assistant", "content": None, "tool_calls": calls}] + [
        {"role": "tool", "tool_call_id": f"call_{d}", "content": json.dumps(
            {"date": f"2026-12-{d:02d}", "free": d % 11, "ids": [f"ROPE-{j:02d}" for j in range(1, 2 + d % 5)]})} for d in days]


def conversations():
    """What trim() can be given: Gearlog's own list in the middle of a task, and longer talks with several questions."""
    task = [SYSTEM, user("On which of these days can we have eight ropes for the Hampta Pass sweep?")]
    for days in ((5,), (6, 7), (8,), (9,), (10, 11, 12), (13,)):
        task += stock(*days)
    talk = [SYSTEM]
    for n, day in ((1, 14), (2, 15), (3, 16)):
        talk += [user(f"Question {n}: how many ropes are free on 2026-12-{day}?")] + stock(day)
        talk.append({"role": "assistant", "content": f"Answer {n}: there are " + "enough ropes on that day. " * n})
    return [("a task in the middle of its work", task),
            ("a talk with four questions, the last one in the middle of its work",
             talk + [user("Question 4: and which ropes are free on all of the next days?")] + stock(17) + stock(18) + stock(19, 20)),
            ("a talk with four questions, the last one just asked", talk + [user("Question 4: and which of these days is the best?")]),
            ("the first call of a task", task[:2])]


def one(context, messages, budget, older):
    """The messages to send. older: when nothing came after the question, does the newest older unit count as "the newest"?"""
    question = [m for m in messages if m["role"] == "user"][-1]
    used, kept, newest = context.tokens(messages[0]) + context.tokens(question), [], True
    for unit in reversed(context.units(messages[1:])):
        if unit == [question]:
            kept.insert(0, unit)
            newest = newest and older
            continue
        size = sum(context.tokens(m) for m in unit)
        if not newest and used + size > budget:
            break
        kept.insert(0, unit)
        used, newest = used + size, False
    if [question] not in kept:
        kept.insert(0, [question])
    return [messages[0]] + [m for unit in kept for m in unit]


def right(context, messages, budget):
    """Every answer that is right. A unit that fills the budget to the last token may stay or go: both readings of "fits"."""
    return [one(context, messages, b, older) for b in (budget, budget - 1) for older in (False, True)]


def reason(context, msgs, got, want):
    """Why got is not a conversation to send, in one or two sentences."""
    question = [m for m in msgs if m["role"] == "user"][-1]
    if not got or got[0] != msgs[0]:
        return "the system message comes first, always."
    if any(m not in msgs for m in got):
        return "there is a message in it that was not in the list."
    twice = [m for m in got if got.count(m) > 1]
    if twice:
        return f"{'the question' if question in twice else 'a message'} is in it twice."
    if question not in got:
        return ("the question is gone. The last message from the user is what the model has to answer, so it is always sent, however old "
                "it is." + (" (An older question was kept in its place.)" if any(m["role"] == "user" for m in got) else ""))
    calls = {c["id"] for m in got for c in m.get("tool_calls") or []}
    results = {m["tool_call_id"] for m in got if m["role"] == "tool"}
    if results - calls:
        return "a tool result was kept without the call that asked for it. Walk back unit by unit, not message by message."
    if calls - results:
        return "a call was kept without its result. Walk back unit by unit, not message by message."
    places = [msgs.index(m) for m in got]
    if places != sorted(places):
        return "the messages are not in their old order, with the question where it stood."
    rest, kept = ([m for m in some[1:] if m != question] for some in (msgs, got))
    if rest and not kept:
        return ("the newest unit is missing. Send it even when it alone is over the budget: it holds the result that the model has just "
                "asked for.")
    if kept and kept[-1] != rest[-1]:
        return "the newest messages are missing. Begin at the end of the list and walk back."
    if kept != rest[len(rest) - len(kept):]:
        if kept[0]["role"] == "user" and kept[1:] == rest[len(rest) - len(kept) + 1:]:
            return ("an old question was kept, and what came after it was left out. The question that must stay is the last message from the "
                    "user, not the first.")
        return "there is a hole between the messages that were kept: stop at the first unit that does not fit."
    if len(got) > len(want):
        return (f"{sum(map(context.tokens, got))} tokens is too much. Everything that is sent counts: the system message, the question, and every "
                "message of a unit, the results too.")
    return "one more unit would have fitted. Does the question count only once, and is every size the number that tokens() gives?"


def test_trim_context(fake):
    def check():
        import context
        for name, msgs in conversations():
            before = copy.deepcopy(msgs)
            for budget in (100000, *range(sum(map(context.tokens, msgs)) + 10, 40, -7)):
                got, trouble = r.attempt(context.trim, msgs, budget)
                if trouble:
                    return r.failed("trim_context", f"With {name} and a budget of {budget} tokens, {trouble}")
                if msgs != before:
                    return r.failed("trim_context", "trim() changed the list it was given. Build a new list instead: the agent keeps the "
                                    "full conversation for the later steps.", f"{len(before)} messages in the old list", f"{len(msgs)} messages")
                if got is None:
                    return r.failed("trim_context", "trim() gave back nothing. The list of messages to send comes back with return.", "a list of messages", None)
                if not isinstance(got, list) or not all(isinstance(m, dict) for m in got):
                    return r.failed("trim_context", "trim() returns one list of messages. (Units are lists themselves: take the messages "
                                    "out of them.)", "a list of messages", f"{type(got).__name__}: {str(got)[:120]}")
                wants = right(context, msgs, budget)
                if got not in wants:
                    return r.failed("trim_context", f"With {name} and a budget of {budget} tokens: {reason(context, msgs, got, wants[0])}",
                                    f"{len(wants[0])} messages", f"{len(got)} messages")
        r.passed("trim_context", "The system message and the question are always sent, the newest messages fill the rest of the budget, "
                 "and no tool result is cut from the call that asked for it.")
    r.task("trim_context", check)


def says_saved(back, note) -> bool:
    """remember()'s result names the note. Something of the learner's own beside it does no harm, but an error would tell the model that it failed."""
    return isinstance(back, dict) and back.get("saved") == note and "error" not in back


def test_notes_memory(fake):
    def check():
        import agent
        import notes

        def saved():
            """What load() finds, or None when it cannot read the file."""
            try:
                return notes.load()
            except ValueError:
                return None

        empty = notes.system_prompt("Base.")
        if empty != "Base.":
            return r.failed("notes_memory", "Without notes, system_prompt(base) returns base and nothing more.", "Base.", empty)
        note, second = "ROPE-07 has a frayed sheath: do not issue it.", "The satellite phone SAT-02 needs a new battery."
        fake.script = scripted(Reply.tool("remember", {"note": note}), Reply("Noted."))
        _, trouble = r.attempt(agent.run, "Remember: ROPE-07 has a frayed sheath, do not issue it.")
        if trouble:
            return r.failed("notes_memory", trouble + (" The folder memory/ is not there yet: os.makedirs(folder, exist_ok=True) makes "
                                                       "it." if "No such file" in trouble else ""))
        if saved() != [note]:
            return r.failed("notes_memory", "After one note, load() should find a list with that note. Write the list to the file NOTES with "
                            "json.dump.", [note], "load() cannot read the file" if saved() is None else saved())
        back = notes.remember(second)
        now = saved()
        if now is None:
            return r.failed("notes_memory", "After a second note, load() cannot read the file any more: it holds two lists, one behind the "
                            "other. Mode \"a\" adds to the end of a file, and a JSON file has room for one list only. Read the old notes "
                            "with load(), add the new one, and write the whole list again, with mode \"w\".", [note, second],
                            open(notes.NOTES, encoding="utf-8").read()[:160])
        if note not in now:
            return r.failed("notes_memory", "The second note has replaced the first one, so Gearlog has forgotten ROPE-07. Read the old "
                            "notes with load(), add the new one to that list, and write the whole list.", [note, second], now)
        if sorted(now) != sorted([note, second]):
            return r.failed("notes_memory", "After two different notes, load() should find both of them.", [note, second], now)
        if not says_saved(back, second):
            return r.failed("notes_memory", "remember() returns {\"saved\": note}: that is what the model reads as the tool's result.",
                            {"saved": second}, back)
        more = set(back) - {"saved"}
        back = notes.remember(note)
        if sorted(saved() or []) != sorted([note, second]):
            return r.failed("notes_memory", "A note that is there already is not saved a second time.", [note, second], saved())
        if not says_saved(back, note):
            return r.failed("notes_memory", "remember() returns {\"saved\": note}, also when the note was there already: that is what the "
                            "model reads as the tool's result.", {"saved": note}, back)
        fake.reset()
        fake.script = scripted(Reply("Eight ropes are free, but not ROPE-07."))
        told = notes.system_prompt("Base.")
        if not isinstance(told, str):
            return r.failed("notes_memory", "With notes in the file, system_prompt(base) must give the whole text back with return.", "a text",
                            "nothing" if told is None else f"{type(told).__name__}: {told}")
        agent.run("Which ropes can we issue tomorrow?")
        system = fake.chat_requests[0]["messages"][0]["content"]
        lines = [line.rstrip() for line in system.rstrip().splitlines()]
        want = (agent.SYSTEM + f"\n\n{HEADING}\n- {note}\n- {second}").splitlines()
        if lines != want and lines != want[:-2] + [want[-1], want[-2]]:  # the notes in any order
            why = ("The next session's system message still begins with base, the text it was given" if not system.startswith(agent.SYSTEM) else
                   f"The line \"{HEADING}\" is missing in the next session's system message" if HEADING not in lines else
                   "Every note gets a line of its own, \"- \" and the note" if not {f"- {note}", f"- {second}"} <= set(lines) else
                   "In the next session's system message, base comes first, then a blank line, the heading, and the notes")
            return r.failed("notes_memory", why + ".", f"... Be brief.\n\n{HEADING}\n- {note}\n- {second}", "..." + system[-190:])
        third = "Oxygen set OXY-04 is empty."
        p = subprocess.run([sys.executable, "-c", f"import notes; notes.remember({third!r})"], capture_output=True, text=True, timeout=60)
        if p.returncode:
            return r.failed("notes_memory", "In a new run of the program, remember() stopped with " +
                            r.sentence((p.stderr.strip().splitlines() or ["an error"])[-1][:200]))
        if sorted(saved() or []) != sorted([note, second, third]):
            return r.failed("notes_memory", "The program was started again, and it saved one more note. After that the older notes were gone from the "
                            "file. A list that you keep in a variable is empty again at every start: load() knows what is in the file.",
                            [note, second, third], "load() cannot read the file" if saved() is None else saved())
        r.passed("notes_memory", "Two notes were saved, a new session started knowing both, and a third one was added to them. Memory is a file and "
                 "a prompt." + (f" (Your result also has {', '.join(sorted(map(str, more)))}. The task did not ask for that, and it does no harm.)" if more else ""))
    r.task("notes_memory", check)
