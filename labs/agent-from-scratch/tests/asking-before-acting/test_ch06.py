"""Chapter 6: tools that write wait for a person's yes; a dry run writes nothing and says what it would have done."""
import json

import r
from conftest import Reply, scripted

FILES = ("guard", "agent")  # the learner's files, loaded before the check begins
RESERVE = {"kind": "rope", "count": 2, "date": "2026-12-07", "mission": "Solang drill"}
ARGUMENTS = {"reserve_gear": RESERVE, "log_callout": {"area": "Solang", "summary": "a twisted ankle, one person"},
             "remember": {"note": "OXY-02 is empty: do not issue it."}, "check_stock": {"kind": "rope", "date": "2026-12-07"}}
ASKED = []  # what confirm was asked


def person(answer):
    """A confirm function that keeps what it was asked and always gives this answer."""
    def confirm(name, args):
        ASKED.append((name, args))
        return answer
    confirm.__qualname__ = "confirm"  # the name in Python's own error messages
    ASKED.clear()
    return confirm


def run_with(fake, **kw):
    """A task in which the model asks for two ropes: (how many were booked, the tool message as data)."""
    import agent
    import store
    fake.reset()
    fake.script = scripted(Reply.tool("reserve_gear", RESERVE), Reply("Done."))
    before = len(store.reservations())
    agent.run("Reserve two ropes for the Solang drill on 2026-12-07.", **kw)
    results = [m["content"] for m in fake.chat_requests[1]["messages"] if m.get("role") == "tool"] if len(fake.chat_requests) > 1 else []
    return len(store.reservations()) - before, (r.data(results[0])[0] if results else None) or {}


def writes():
    """The tools that write, as the learner's tools.py names them; reserve_gear first."""
    import tools
    return ["reserve_gear"] + sorted(tools.WRITES - {"reserve_gear"})


def says(task, name, wrap, **kw):
    """What gate() gives back for a call: "run it" for None, a dictionary for a JSON text. Anything else is reported (and None comes
    back). wrap: what the JSON text should hold."""
    import guard
    out, trouble = r.attempt(guard.gate, name, json.dumps(ARGUMENTS[name]), **kw)
    if trouble:
        return r.failed(task, trouble)
    if out is None:
        return "run it"
    if not isinstance(out, str):
        return r.failed(task, f"For {name}, gate() gave back a {type(out).__name__}. The model reads text, so turn it into JSON text with "
                        "json.dumps(...).", "JSON text", f"{type(out).__name__}: {out}")
    found, _ = r.data(out)
    if not isinstance(found, dict):
        return r.failed(task, f"For {name}, gate() gave back a text that is not a JSON object. It takes the place of a tool's result, so it "
                        f"has the same form: put {wrap} into a dictionary, and make text of that with json.dumps(...).", "{...}", out)
    return found


def test_confirm_writes(fake):
    def check():
        sentence = "the sentence under the key \"error\""
        if says("confirm_writes", "reserve_gear", sentence, confirm=person(False)) is None:
            return None
        added, _ = run_with(fake, confirm=person(False))
        if not ASKED:
            return r.failed("confirm_writes", "The model asked for reserve_gear, a tool that writes, and nobody was asked. Call confirm with the "
                            "tool's name and the arguments, and let its answer decide.", "confirm('reserve_gear', {...})", "no question")
        if ASKED != [("reserve_gear", RESERVE)]:
            return r.failed("confirm_writes", "Ask the person once for each write." if len(ASKED) > 1 else
                            "confirm(name, args) gets the tool's name and the arguments as data." +
                            (" They are still JSON text here: parsed(arguments) makes a dictionary of them." if isinstance(ASKED[0][1], str) else ""),
                            [("reserve_gear", RESERVE)], ASKED)
        if added:
            return r.failed("confirm_writes", "The person said no, and the ropes were booked. After a no, gate() returns a text: only None lets "
                            "the tool run.", "0 ropes booked", f"{added} ropes booked")
        for name in writes():
            answer = says("confirm_writes", name, sentence, confirm=person(False))
            if answer is None:
                return None
            error = str(answer.get("error")) if isinstance(answer, dict) else ""
            if "said no" not in error:
                return r.failed("confirm_writes", f"The person said no to {name}, and the model must read that: give it the error from the "
                                "lesson's table, under the key \"error\".", {"error": f"not done: the quartermaster said no to {name}. ..."},
                                "None: the tool would run" if answer == "run it" else answer)
            if name not in error:
                return r.failed("confirm_writes", f"The person said no to {name}, and the error speaks of another tool. Put the name that gate() "
                                "was given into the text.", f"... said no to {name}. ...", error)
        added, _ = run_with(fake, confirm=person(True))
        if added != 2:
            return r.failed("confirm_writes", "The person said yes, so the tool must run: return None.", "2 ropes booked", f"{added} ropes booked")
        if len(ASKED) != 1:
            return r.failed("confirm_writes", "Ask the person once for each write.", 1, len(ASKED))
        found, trouble = r.attempt(run_with, fake)
        if trouble:
            return r.failed("confirm_writes", "When nobody hands over a confirm function, confirm is None, and that counts as a no. Look at that "
                            "before you call it: " + trouble)
        if found[0] or not found[1].get("error"):
            return r.failed("confirm_writes", "With no confirm function at all, nothing may be written, and the model must get an error: the "
                            "safe default is no.", "0 ropes booked, an error", f"{found[0]} ropes booked, {found[1]}")
        answer = says("confirm_writes", "check_stock", sentence, confirm=person(False))
        if answer is None:
            return None
        if ASKED or answer != "run it":
            return r.failed("confirm_writes", "Tools that only read run without a question: for check_stock, return None and ask nobody.",
                            "None, no question", f"{'None' if answer == 'run it' else answer}, {'a question' if ASKED else 'no question'}")
        r.passed("confirm_writes", "No yes, no write: the model can ask for anything, and your code decides what happens.")
    r.task("confirm_writes", check)


ABOUT = {"dry_run": "It is True: this was a dry run.", "would_call": "It is the name of the tool that the model asked for.",
         "arguments": "They are the arguments as data: parsed(arguments) makes a dictionary of the JSON text.",
         "note": "Copy it from the lesson's table word for word: it tells the model what to say to the person."}


def test_dry_run(fake):
    def check():
        for name in writes():
            answer = says("dry_run", name, "the four fields", confirm=person(True), dry_run=True)
            if answer is None:
                return None
            if ASKED:
                return r.failed("dry_run", "In a dry run nothing is written, so there is nothing to confirm: answer before you ask anybody.",
                                "no question", f"confirm{ASKED[0]}")
            if answer == "run it":
                return r.failed("dry_run", f"In a dry run, gate() let {name} run: it returned None. Return the four fields instead, as JSON text.",
                                "JSON text", None)
            want = {"dry_run": True, "would_call": name, "arguments": ARGUMENTS[name],
                    "note": "a dry run: nothing was written. Tell the person what would have been done."}
            for field, value in want.items():
                if field not in answer:
                    return r.failed("dry_run", f"The answer for {name} has no field \"{field}\".", list(want), list(answer))
                if answer[field] != value or type(answer[field]) is not type(value):
                    return r.failed("dry_run", f"In the answer for {name}, the field \"{field}\" is not right yet. {ABOUT[field]}", value,
                                    repr(answer[field]) if isinstance(answer[field], str) and not isinstance(value, str) else answer[field])
            if len(answer) > len(want):
                return r.failed("dry_run", f"The answer for {name} has more than the four fields from the table.", list(want), list(answer))
        added, _ = run_with(fake, confirm=person(True), dry_run=True)
        if added:
            return r.failed("dry_run", "A dry run wrote to the records.", "0 ropes booked", f"{added} ropes booked")
        answer = says("dry_run", "check_stock", "the four fields", dry_run=True)
        if answer is None:
            return None
        if answer != "run it":
            return r.failed("dry_run", "Tools that only read run in a dry run, too: the model has to see the stock before it can say what it "
                            "would book. For check_stock, return None.", "None", answer)
        r.passed("dry_run", "The dry run showed exactly what Gearlog would write, and the records did not change.")
    r.task("dry_run", check)
