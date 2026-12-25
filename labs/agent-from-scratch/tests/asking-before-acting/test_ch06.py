"""Chapter 6: tools that write wait for a person's yes; a dry run writes nothing and says what it would have done."""
import json
import re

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
        return r.failed(task, trouble + (" gate() does not raise it: it gives it back, as JSON text, and the model reads it." if "said no" in trouble else ""))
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


TABLE = re.compile(r"said no.*(do not|don.t) try again.*tell the person", re.I | re.S)  # the lesson's words
# The same three things in words of one's own: a person did not allow it; do not try again; say so to the person.
DECLINED = re.compile(r"\bquartermaster\b(?! said yes)|\b(said|says?|is|was|got|a|answer\w*)\b[^.!?]{0,40}\bno\b|\bno (to|from|approval|permission|yes)\b|refus|declin|reject|denied|veto|turned down|disapprov|disagree|blocked by|\bpermission\b[^.!?]{0,40}\bnot\b|"
                      r"\b(human|person|somebody|someone|she|he|they)\b[^.!?]{0,30}\b(did not|did\w?n.t|does not|says? no|against)\b|"
                      r"\b(not|no|nobody|never|without|\w+n['\u2019]t|will not)\b[^.!?]{0,40}\b(allow|approv|agree|confirm|permi|consent|want|have|yes)", re.I)
NOT_AGAIN = re.compile(r"\b(do not|don['\u2019]?t|never|should not|must not|no|not|stop|leave|accept|final|will not help|work around|move on)\b[^.!?;]{0,40}\b(again|re-?tr\w+|repeat|second|once more|another time|call|ask|attempt|request|it|here|on)\b"
                       r"|\b(this|that) is final\b|\bfinal (decision|answer|word)\b|\b(trying|asking) again\b|\bretrying\b|\bleave it\b|\bgive up\b|\bone no\b|\binstead of (trying|asking)\b", re.I)
TELL = re.compile(r"\b(tell|inform|let|say|explain|report|answer|pass|mention|notify|advise)\b[^.!?;]{0,30}\b(person|user|them|him|her|rescuer|team|operator|people|not done)\b|\b(person|user)\b[^.!?;]{0,20}\b(told|informed)\b"
                  r"|\b(say|report|explain|relay|pass|intimate|convey|share|be honest)\b[^.!?;]{0,25}\b(that|so|this|it|on|person|user|them)\b", re.I)
AGAIN = re.compile(r"(?<!not )(?<!never )(?<!n.t )(?<!stop )\b(try|ask|call|send|do)\b[^.!?;]{0,15}\b(again|once more)\b", re.I)  # an order to do it again


def not_found(error: str) -> tuple[str, bool]:
    """What the error does not say of the two things to do now, and whether it may well say so in words that this check does not know: people have a hundred ways to say a thing."""
    again, tell = NOT_AGAIN.search(error), TELL.search(error)
    missing = "" if again and tell else "tell the person" if again else "not ask for it a second time" if tell else "not ask for it a second time, and tell the person"
    return missing, len(error.split()) >= (14 if again or tell else 16) and not (AGAIN.search(error) and not again)


def test_confirm_writes(fake):
    def check():
        sentence = "the sentence under the key \"error\""
        if says("confirm_writes", "reserve_gear", sentence, confirm=person(False)) is None:
            return None
        own = wish = ""  # the learner's own words for the no, when they are not the table's, and what this check did not find in them
        added, _ = run_with(fake, confirm=person(False))
        if not ASKED:
            return r.failed("confirm_writes", "The model asked for reserve_gear, a tool that writes, and nobody was asked. Call confirm with the "
                            "tool's name and the arguments, and let its answer decide.", "confirm('reserve_gear', {...})", "no question")
        if ASKED != [("reserve_gear", RESERVE)]:
            return r.failed("confirm_writes", "Ask the person once for each write." if len(ASKED) > 1 else
                            "confirm(name, args) gets the tool's name first, and then the arguments." if isinstance(ASKED[0][0], dict) else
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
            if not DECLINED.search(error):
                return r.failed("confirm_writes", f"The person said no to {name}, and the model must read that: give it the error from the "
                                "lesson's table, under the key \"error\".", {"error": f"not done: the quartermaster said no to {name}. ..."},
                                "None: the tool would run" if answer == "run it" else answer)
            if name not in error:
                return r.failed("confirm_writes", f"The person said no to {name}, and the error speaks of another tool. Put the name that gate() "
                                "was given into the text.", f"... said no to {name}. ...", error)
            missing, unsure = not_found(error)
            if missing and not unsure:
                return r.failed("confirm_writes", "The error says what happened, but not all of what the model should do now: " + missing + ". In the lesson's table it has one sentence more.", f"not done: the quartermaster said no to {name}. Do not try again; tell the person it was not done.",
                                error)
            own = own or ("" if TABLE.search(error) else error)
            wish = wish or missing
        import guard
        for name in writes():
            out, trouble = r.attempt(guard.gate, name, json.dumps(ARGUMENTS[name]), confirm=person(True))
            if trouble or out is not None:
                return r.failed("confirm_writes", trouble or f"The person said yes to {name}. gate() then returns None, and nothing else: agent.py runs the "
                                "tool.", "None", out)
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
        r.passed("confirm_writes", "No yes, no write: the model can ask for anything, and your code decides what happens."
                 + (f" One thing to look at: Check did not find in your error that the model should {wish}. If you said it in other words, all is well." if wish else
                    " Your words for the no are not the table's, and that is fine: they say who said no, and what the model should do now. See in a run of your own what it tells the person." if own else ""))
    r.task("confirm_writes", check)


ABOUT = {"dry_run": "It is True: this was a dry run.", "would_call": "It is the name of the tool that the model asked for.",
         "arguments": "They are the arguments as data: parsed(arguments) makes a dictionary of the JSON text.",
         "note": "Copy it from the lesson's table word for word: it tells the model what to say to the person."}


def test_dry_run(fake):
    def check():
        more = set()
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
            if "error" in answer:
                return r.failed("dry_run", f"The answer for {name} has the four fields, and an \"error\" beside them. Nothing went wrong in a dry run: "
                                "with an error in the answer, the model would tell the person that the booking failed.", list(want), list(answer))
            more |= set(answer) - set(want)
        added, _ = run_with(fake, confirm=person(True), dry_run=True)
        if added:
            return r.failed("dry_run", "A dry run wrote to the records.", "0 ropes booked", f"{added} ropes booked")
        answer = says("dry_run", "reserve_gear", "the four fields", dry_run=True)
        if answer is None:
            return None
        if answer == "run it" or answer.get("dry_run") is not True:
            return r.failed("dry_run", "A dry run needs no confirm function: nobody is asked, so nobody has to be there. This one had none, and gate() did "
                            "not give back the four fields. Look at dry_run before you look at confirm.", "the four fields",
                            "None: the tool would run" if answer == "run it" else answer)
        answer = says("dry_run", "reserve_gear", "the four fields", confirm=person(True))
        if answer is None:
            return None
        if answer != "run it":
            return r.failed("dry_run", "This was no dry run: dry_run was False, and the person said yes. gate() should return None, so that the tool runs. "
                            "Answer with the four fields only when dry_run is True.", "None", answer)
        answer = says("dry_run", "check_stock", "the four fields", dry_run=True)
        if answer is None:
            return None
        if answer != "run it":
            return r.failed("dry_run", "Tools that only read run in a dry run, too: the model has to see the stock before it can say what it "
                            "would book. For check_stock, return None.", "None", answer)
        r.passed("dry_run", "The dry run showed exactly what Gearlog would write, and the records did not change."
                 + (f" One thing to tidy up: beside the four fields of the table, your answer also has {', '.join(sorted(more))}. The model reads "
                    "every field, so give it only what it needs." if more else ""))
    r.task("dry_run", check)
