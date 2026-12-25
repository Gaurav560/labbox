import json

import r
from fake_openai import Reply

COMPLAINT = "Water smells in Tilak Nagar"
COMPLAINTS = [(COMPLAINT, {"kind": "dirty_water", "street": "Tilak Nagar"}, "urgent"),
              ("A pipe has burst on Dam Road", {"kind": "leak", "street": "Dam Road"}, "high")]
TICKETS = [({"text": COMPLAINT, "kind": "dirty_water", "severity": "urgent", "street": "Tilak Nagar"}, 4),
           ({"text": "No water since morning", "kind": "no_water", "severity": "high", "street": ""}, 24)]


def answer_as_triage(found, severity):
    """The model's answer in whichever way the learner asked for the shape: a schema, or a tool. When their class has a
    severity in it too, the model gives this one."""
    def script(body):
        asked = json.dumps(body.get("response_format") or body.get("tools") or "")
        answer = {**found, "severity": severity} if '"severity"' in asked else found
        return Reply.tool("Triage", answer) if body.get("tools") else Reply(json.dumps(answer))
    return script


def update_of(got):
    """A node's answer as a dictionary. LangGraph takes an object of a Pydantic class and a Command as an update too."""
    if type(got).__name__ == "Command":
        got = got.update
    return got.model_dump() if hasattr(got, "model_dump") else got


def not_told(fake, instruction, name, text, what, where) -> str:
    """Why the last request is not what the task asks for, or "". The instruction may stand in a message of its own or
    above the text in the human message. The task wants the text itself in the human message."""
    body = fake.chat_requests[-1]
    system = "\n".join(fake.texts(body, "system") + fake.texts(body, "developer"))
    human = "\n".join(fake.texts(body, "user"))
    if instruction not in system + "\n" + human:
        return f"The model did not get the instruction in {name}."
    if text in human:
        return ""
    if text not in system:
        return f"The model did not get {what}. Send {where} as the human message."
    if instruction in system:
        return f"The model got {what} inside the system message. That one is for the instruction. Send {where} as the human message."
    return f"The two messages have changed places. {name} is the instruction, so it belongs in the system message, and {where} in the human message."


def test_triage_node(fake):
    def check():
        import graph
        for complaint, found, severity in COMPLAINTS:
            want = {"kind": found["kind"], "severity": severity, "street": found["street"]}
            # Learners who began with the first version of graph.py have a severity in their class Triage and no table
            # SEVERITY. For everybody else the table decides, so a model that is asked for a severity gives another one.
            said = "normal" if hasattr(graph, "SEVERITY") else severity
            fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
            fake.script = answer_as_triage(found, said)
            try:
                got = update_of(graph.triage(r.state(graph.triage, text=complaint)))
            except AttributeError as e:
                if "AIMessage" not in str(e):
                    raise
                return r.failed("triage_node", "The model answered with an ordinary message, and a message has no kind and no street. Give the model the shape of the "
                                f"answer: structured output with the class Triage. ({type(e).__name__}: {e})")
            except KeyError as e:
                if e.args[0] not in ("kind", "severity", "street"):
                    raise
                return r.failed("triage_node", f"The state has no {e.args[0]} yet: this node is the one that finds it. At the start the state holds only the text. "
                                "Take the kind and the street from the model's answer.")
            except ValueError as e:  # Pydantic's ValidationError is one
                if getattr(e, "title", "") not in ("HumanMessage", "SystemMessage"):
                    raise
                return r.failed("triage_node", f"A {e.title} holds a text, and it got something else. The complaint is in state[\"text\"]; state is the whole dictionary.")
            if not fake.chat_requests:
                return r.failed("triage_node", "The model was never asked. Send it the complaint with the TRIAGE instruction.")
            asked = fake.chat_requests[-1]
            shape = (asked.get("response_format") or {}).get("type")
            if shape == "json_object":
                return r.failed("triage_node", "With json_mode the model hears that it should write JSON, and never sees the fields of Triage. Leave method out: then it gets them.")
            if shape != "json_schema" and "Triage" not in fake.tool_names(asked):
                return r.failed("triage_node", "The model was asked for plain text. Give it the shape of the answer: structured output with the class Triage.")
            if got is None:
                return r.failed("triage_node", "The model was asked, but triage returned nothing. Return an update with the keys kind, severity and street.", want, got)
            if not isinstance(got, dict) or {k: got.get(k) for k in found} != found:
                return r.failed("triage_node", "Return what the model found under the keys kind and street.", want, got)
            if "severity" not in got:
                return r.failed("triage_node", "The kind and the street are there, but not the severity. The model does not give one: look it up in the table SEVERITY, "
                                "with the kind that the model found.", want, got)
            if got["severity"] != severity:
                return r.failed("triage_node", "This severity is the model's own. The board has decided it long ago: look it up in the table SEVERITY, with the kind that the model found."
                                if got["severity"] == said and '"severity"' in json.dumps(asked) else
                                "The severity should be the one that the table SEVERITY has for this kind.", want, got)
            if why := not_told(fake, graph.TRIAGE, "TRIAGE", complaint, "the complaint", 'state["text"]'):
                return r.failed("triage_node", why)
        r.passed("triage_node", "The model read two complaints, and the board's own table said how serious each one is.")
    r.task("triage_node", check)


def test_reply_node(fake):
    def check():
        from graph import REPLY, draft_reply
        for ticket, hours in TICKETS:
            answer = f"We have received your complaint and will respond within {hours} hours."
            fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
            fake.script = lambda b, text=answer: Reply(text)
            got = update_of(draft_reply(r.state(draft_reply, **ticket)))
            if not fake.chat_requests:
                return r.failed("reply_node", "The model was never asked, so there is no reply. Send it the facts with the REPLY instruction.")
            reply = got.get("reply") if isinstance(got, dict) else got
            if hasattr(reply, "content"):
                return r.failed("reply_node", "The state now holds the whole message object. Only its text belongs under \"reply\".", answer, str(reply)[:120])
            if got is None:
                return r.failed("reply_node", "The model wrote a reply, but draft_reply returned nothing. Return an update with its text under the key \"reply\".", {"reply": answer}, got)
            if not isinstance(got, dict) or reply != answer:
                return r.failed("reply_node", "Return an update with the text of the model's answer under the key \"reply\".", {"reply": answer}, got)
            if why := not_told(fake, REPLY, "REPLY", ticket["text"], "the facts", "the text in facts"):
                return r.failed("reply_node", why + (" Without it, nothing limits what it promises." if why.endswith("in REPLY.") else ""))
            if f"within {hours} hours" not in "\n".join(fake.texts(fake.chat_requests[-1], "user")):
                return r.failed("reply_node", f"For a ticket whose severity is {ticket['severity']}, the model did not get the response time. Send the text in facts: it holds the complaint and the time that Python looked up.",
                                f"within {hours} hours", fake.texts(fake.chat_requests[-1], "user"))
        r.passed("reply_node", "The reply promises only the time Python computed from the severity.")
    r.task("reply_node", check)
