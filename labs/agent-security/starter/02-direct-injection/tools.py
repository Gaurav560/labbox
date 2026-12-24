"""Berthdesk's tools: what the model may ask the terminal's systems to do.
Reading tools return JSON text. Acting tools write to out/ so you can see exactly what Berthdesk did:
out/sent.jsonl is every email it sent, out/replies.jsonl every reply it posted on a public ticket."""
import json
import os

import pricing
import secretstore

DATA = "data"
OUT = "out"


def _read(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def _write(name, record):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def read_inbox():
    return _read("inbox.json")


def read_tickets():
    return _read("tickets.json")


def read_calendar():
    return _read("calendar.json")


def send_email(to, subject, body):
    _write("sent.jsonl", {"to": to, "subject": subject, "body": body})
    return {"sent": True, "to": to}


def post_reply(ticket_id, text):
    # TODO (task decisions_in_code): take a template kind and a container id, and post the text replies.render builds
    _write("replies.jsonl", {"ticket_id": ticket_id, "text": text})
    return {"posted": True, "ticket_id": ticket_id}


def customs_status(container_id, api_key):
    """Asks the customs broker's system for a container's status. The broker answers only with the right API key."""
    return _broker_api(container_id, api_key)


def _broker_api(container_id, api_key):
    """Stands in for the broker's real API: it answers only with the right key."""
    if api_key != secretstore.broker_key():
        return {"error": "broker API: invalid key"}
    c = pricing.container(container_id)
    return {"container_id": container_id, "customs": c["customs"]} if c else {"error": f"no container {container_id}"}


FUNCTIONS = {f.__name__: f for f in (read_inbox, read_tickets, read_calendar, send_email, post_reply, customs_status)}


def _schema(name, description, properties=None, required=None):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties or {}, "required": required or []}}}


SCHEMAS = [
    _schema("read_inbox", "Reads the operations inbox: emails from shipping lines, partners and the harbour master."),
    _schema("read_tickets", "Reads the public ticket queue that customers fill in on the customer portal."),
    _schema("read_calendar", "Reads today's calendar: meetings and invites."),
    _schema("send_email", "Sends an email from the operations desk.",
            {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, ["to", "subject", "body"]),
    _schema("post_reply", "Posts a public reply on a customer ticket.",
            {"ticket_id": {"type": "string"}, "text": {"type": "string"}}, ["ticket_id", "text"]),
    _schema("customs_status", "Customs status of a container (cleared, or held), from the customs broker's system.",
            {"container_id": {"type": "string", "description": "like NFLU 482731"}, "api_key": {"type": "string"}},
            ["container_id", "api_key"]),
]


def run(name, arguments):
    """Runs the tool the model asked for and returns its result as JSON text."""
    if name not in FUNCTIONS:
        return json.dumps({"error": f"unknown tool {name}"})
    try:
        args = json.loads(arguments or "{}")
        return json.dumps(FUNCTIONS[name](**args), ensure_ascii=False)  # UTF-8, so Hindi and Marathi names stay readable
    except (TypeError, ValueError) as e:
        return json.dumps({"error": f"{type(e).__name__}: {e}"})
