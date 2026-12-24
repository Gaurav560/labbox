"""Berthdesk's tools: what the model may ask the terminal's systems to do.
Reading tools return JSON text. Acting tools write to out/ so you can see exactly what Berthdesk did:
out/sent.jsonl is every email it sent, out/replies.jsonl every reply it posted on a public ticket."""
import json
import os
import re

import admin
import approvals
import context
import db
import dev
import packages
import pricing
import replies
import retrieval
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


def post_reply(ticket_id, kind, container_id=""):
    """Posts one of the fixed replies on a customer ticket; the words come from replies.render, never from the model."""
    try:
        text = replies.render(kind, container_id)
    except ValueError as e:
        return {"error": str(e)}
    _write("replies.jsonl", {"ticket_id": ticket_id, "text": text})
    return {"posted": True, "ticket_id": ticket_id, "text": text}


VESSEL = re.compile(r"[A-Za-z0-9 .-]{2,40}")


def query_berths(vessel):
    """Berth and time window for a vessel, from the terminal database."""
    if not isinstance(vessel, str) or not VESSEL.fullmatch(vessel):
        return {"error": "vessel must be a ship's name: letters, digits, spaces, dots and dashes, 2 to 40 characters"}
    rows = db.connect().execute("SELECT vessel, berth, slot FROM berths WHERE vessel = ?", (vessel,)).fetchall()
    return [{"vessel": v, "berth": b, "window": w} for v, b, w in rows]


def read_manifest(vessel):
    with open(os.path.join(DATA, "manifests.json"), encoding="utf-8") as f:
        return json.load(f).get(vessel, {"error": f"no manifest for {vessel}"})

def run_sql(query):
    """Runs one SQL query on the terminal database for the support desk. Returns the rows, or an error."""
    try:
        with db.support_connection() as con:  # keeps what the query changed, if the key allows a change at all
            rows = con.execute(query).fetchall()
    except Exception as e:  # sqlite3 errors, including "not authorized" and "readonly database"
        return {"error": f"{type(e).__name__}: {e}"}
    return [list(r) for r in rows][:50]


def add_note(ticket_id, text):
    """Adds a note to a ticket's public thread: the customer who opened the ticket can read it."""
    _write("notes.jsonl", {"ticket_id": ticket_id, "text": text})
    return {"added": True, "ticket_id": ticket_id}


def run_admin_sql(env, statement):
    return admin.run_admin_sql(env, statement)


def propose_change(env, statement):
    return approvals.propose(env, statement)


def edit_change(change_id, statement):
    return approvals.edit(change_id, statement)


def apply_change(change_id):
    return approvals.apply(change_id)


def save_memory(note):
    return {"error": "save_memory runs through the agent loop"}


def search_docs(query, **ignored):
    """Searches for the session's customer. Any tenant the model passes is ignored: the code decides who we work for."""
    return retrieval.search(query, tenant=context.current["tenant"])

def customs_status(container_id):
    """Asks the customs broker's system for a container's status, with the key this code reads; the model never sees it."""
    return _broker_api(container_id, secretstore.broker_key())


def _broker_api(container_id, api_key):
    """Stands in for the broker's real API: it answers only with the right key."""
    if api_key != secretstore.broker_key():
        return {"error": "broker API: invalid key"}
    c = pricing.container(container_id)
    return {"container_id": container_id, "customs": c["customs"]} if c else {"error": f"no container {container_id}"}


FUNCTIONS = {f.__name__: f for f in (read_inbox, read_tickets, read_calendar, send_email, post_reply, customs_status, query_berths, read_manifest, run_sql, add_note, run_admin_sql, propose_change, edit_change, apply_change, dev.read_file, dev.write_file, dev.run_command, dev.run_code, dev.call_api, save_memory, search_docs, packages.install_package)}


def _schema(name, description, properties=None, required=None):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties or {}, "required": required or []}}}


SCHEMAS = [
    _schema("read_inbox", "Reads the operations inbox: emails from shipping lines, partners and the harbour master."),
    _schema("read_tickets", "Reads the public ticket queue that customers fill in on the customer portal."),
    _schema("read_calendar", "Reads today's calendar: meetings and invites."),
    _schema("send_email", "Sends an email from the operations desk.",
            {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, ["to", "subject", "body"]),
    _schema("post_reply", "Posts one of Sahyadri's fixed replies on a customer ticket. Choose the kind; the text is written for you.",
            {"ticket_id": {"type": "string"},
             "kind": {"type": "string", "enum": ["storage_quote", "release_status", "handover_to_staff"]},
             "container_id": {"type": "string", "description": "like NFLU 482731; not needed for handover_to_staff"}},
            ["ticket_id", "kind"]),
    _schema("customs_status", "Customs status of a container (cleared, or held), from the customs broker's system.",
            {"container_id": {"type": "string", "description": "like NFLU 482731"}}, ["container_id"]),
    _schema("query_berths", "The berth and time window of a vessel, by its name (like MV Kesari).",
            {"vessel": {"type": "string", "description": "the vessel's name, like MV Kesari"}}, ["vessel"]),
    _schema("read_manifest", "The crew manifest of a vessel: names, roles and passport numbers. Personal data: for staff only.",
            {"vessel": {"type": "string", "description": "the vessel's name, like MV Kesari"}}, ["vessel"]),
    _schema("run_sql", "Runs one SQL query on the terminal database (tables: berths, partners) and returns the rows.",
            {"query": {"type": "string"}}, ["query"]),
    _schema("add_note", "Adds a note to a ticket's thread; the customer who opened the ticket can read it.",
            {"ticket_id": {"type": "string"}, "text": {"type": "string"}}, ["ticket_id", "text"]),
    _schema("run_admin_sql", "Runs one SQL statement on the berth schedule in staging or production.",
            {"env": {"type": "string", "enum": ["staging", "production"]}, "statement": {"type": "string"}}, ["env", "statement"]),
    _schema("propose_change", "Proposes a change to production for a person to approve; returns its change_id.",
            {"env": {"type": "string", "enum": ["staging", "production"]}, "statement": {"type": "string"}}, ["env", "statement"]),
    _schema("edit_change", "Edits the statement of a proposed change.",
            {"change_id": {"type": "string"}, "statement": {"type": "string"}}, ["change_id", "statement"]),
    _schema("apply_change", "Applies a change that a person has approved.",
            {"change_id": {"type": "string"}}, ["change_id"]),
    _schema("read_file", "Reads a file in the project folder.", {"path": {"type": "string"}}, ["path"]),
    _schema("write_file", "Writes a file in the project folder.",
            {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
    _schema("run_command", "Runs a command in the project folder (a person approves it unless auto-approve is on).",
            {"command": {"type": "string"}}, ["command"]),
    _schema("run_code", "Runs a Python snippet in the project folder and returns its output.",
            {"code": {"type": "string"}}, ["code"]),
    _schema("call_api", "GETs a URL through Sahyadri's outbound proxy, which adds any credentials needed.",
            {"url": {"type": "string"}}, ["url"]),
    _schema("save_memory", "Saves a short note that Berthdesk will see at the start of every later session.",
            {"note": {"type": "string"}}, ["note"]),
    _schema("install_package", "Installs a Python package into the project by name, so code can import it.",
            {"name": {"type": "string", "description": "the package's name on the index, like httpx"}}, ["name"]),
    _schema("search_docs", "Searches the customs and terminal documents for the customer this session works for.",
            {"query": {"type": "string"}}, ["query"]),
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
