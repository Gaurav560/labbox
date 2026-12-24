import json

import r
from fake_openai import Reply

FOUND = {"kind": "dirty_water", "severity": "urgent", "street": "Tilak Nagar"}
COMPLAINT = "Water smells in Tilak Nagar"
ANSWER = "We have received your complaint and will respond within 4 hours."


def answer_as_triage(body):
    """The model's answer in whichever way the learner asked for the shape: a schema, or a tool."""
    return Reply.tool("Triage", FOUND) if body.get("tools") else Reply(json.dumps(FOUND))


def test_triage_node(fake):
    def check():
        from graph import TRIAGE, triage
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        fake.script = answer_as_triage
        got = triage({"text": COMPLAINT})
        if not fake.chat_requests:
            return r.failed("triage_node", "The model was never asked. Send it the complaint with the TRIAGE instruction.")
        body = fake.chat_requests[-1]
        if (body.get("response_format") or {}).get("type") != "json_schema" and "Triage" not in fake.tool_names(body):
            return r.failed("triage_node", "The model was asked for plain text. Give it the shape of the answer: structured output with the class Triage.")
        if hasattr(got, "model_dump"):  # LangGraph accepts a Pydantic object as an update too
            got = got.model_dump()
        if got is None:
            return r.failed("triage_node", "The model was asked, but triage returned nothing. Return the fields it found.", FOUND, got)
        if got != FOUND:
            return r.failed("triage_node", "Return what the model found, as an update with the keys kind, severity and street.", FOUND, got)
        if TRIAGE not in " ".join(fake.texts(body, "system")):
            return r.failed("triage_node", "The TRIAGE instruction did not reach the model as a system message.")
        if COMPLAINT not in " ".join(fake.texts(body, "user")):
            return r.failed("triage_node", "The complaint did not reach the model. Send state[\"text\"] as the human message.", COMPLAINT, fake.texts(body, "user"))
        r.passed("triage_node", "A node that calls a model is still just a function: state in, an update out.")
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
