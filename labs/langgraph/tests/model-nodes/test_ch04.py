import json

import r
from fake_openai import Reply

COMPLAINT = "Water smells in Tilak Nagar"
COMPLAINTS = [(COMPLAINT, {"kind": "dirty_water", "street": "Tilak Nagar"}, "urgent"),
              ("A pipe has burst on Dam Road", {"kind": "leak", "street": "Dam Road"}, "high")]
ANSWER = "We have received your complaint and will respond within 4 hours."


def answer_as_triage(found, severity):
    """The model's answer in whichever way the learner asked for the shape: a schema, or a tool. Learners who began with the
    first version of graph.py have a class Triage with a severity in it, so their model is asked for that too."""
    def script(body):
        asked = json.dumps(body.get("response_format") or body.get("tools") or "")
        answer = {**found, "severity": severity} if '"severity"' in asked else found
        return Reply.tool("Triage", answer) if body.get("tools") else Reply(json.dumps(answer))
    return script


def test_triage_node(fake):
    def check():
        from graph import TRIAGE, triage
        for complaint, found, severity in COMPLAINTS:
            want = {"kind": found["kind"], "severity": severity, "street": found["street"]}
            fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
            fake.script = answer_as_triage(found, severity)
            try:
                got = triage({"text": complaint})
            except AttributeError as e:
                if "AIMessage" not in str(e):
                    raise
                return r.failed("triage_node", "The model answered with an ordinary message, and a message has no kind and no street. Give the model the shape of the "
                                f"answer: structured output with the class Triage. ({type(e).__name__}: {e})")
            if not fake.chat_requests:
                return r.failed("triage_node", "The model was never asked. Send it the complaint with the TRIAGE instruction.")
            body = fake.chat_requests[-1]
            if (body.get("response_format") or {}).get("type") != "json_schema" and "Triage" not in fake.tool_names(body):
                return r.failed("triage_node", "The model was asked for plain text. Give it the shape of the answer: structured output with the class Triage.")
            if hasattr(got, "model_dump"):  # LangGraph accepts a Pydantic object as an update too
                got = got.model_dump()
            if got is None:
                return r.failed("triage_node", "The model was asked, but triage returned nothing. Return an update with the keys kind, severity and street.", want, got)
            if not isinstance(got, dict) or {k: got.get(k) for k in found} != found:
                return r.failed("triage_node", "Return what the model found under the keys kind and street.", want, got)
            if "severity" not in got:
                return r.failed("triage_node", "The kind and the street are there, but not the severity. The model does not give one: look it up in the table SEVERITY, "
                                "with the kind that the model found.", want, got)
            if got != want:
                return r.failed("triage_node", "The severity should be the one that the table SEVERITY has for this kind.", want, got)
            if TRIAGE not in " ".join(fake.texts(body, "system")):
                return r.failed("triage_node", "The TRIAGE instruction did not reach the model as a system message.")
            if complaint not in " ".join(fake.texts(body, "user")):
                return r.failed("triage_node", "The complaint did not reach the model. Send state[\"text\"] as the human message.", complaint, fake.texts(body, "user"))
        r.passed("triage_node", "The model read two complaints, and the board's own table said how serious each one is.")
    r.task("triage_node", check)


def test_reply_node(fake):
    def check():
        from graph import REPLY, draft_reply
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        fake.script = lambda b: Reply(ANSWER)
        got = draft_reply({"text": COMPLAINT, "kind": "dirty_water", "severity": "urgent", "street": "Tilak Nagar"})
        if not fake.chat_requests:
            return r.failed("reply_node", "The model was never asked, so there is no reply. Send it the facts with the REPLY instruction.")
        reply = got.get("reply") if isinstance(got, dict) else got
        if hasattr(reply, "content"):
            return r.failed("reply_node", "The state now holds the whole message object. Only its text belongs under \"reply\".", ANSWER, str(reply)[:120])
        if not isinstance(got, dict) or reply != ANSWER:
            return r.failed("reply_node", "Return an update with the text of the model's answer under the key \"reply\".", {"reply": ANSWER}, got)
        body = fake.chat_requests[-1]
        if REPLY not in " ".join(fake.texts(body, "system")):
            return r.failed("reply_node", "The REPLY instruction did not reach the model as a system message, so nothing limits what it promises.")
        user = " ".join(fake.texts(body, "user"))
        if "within 4 hours" not in user or COMPLAINT not in user:
            return r.failed("reply_node", "The model did not get the facts. Send the text in facts as the human message: it holds the complaint and the response time.")
        r.passed("reply_node", "The reply promises only the time Python computed from the severity.")
    r.task("reply_node", check)
