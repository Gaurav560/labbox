"""Who can write each of Berthdesk's inputs, and so which ones it may trust.

A source is trusted only when every one of its writers is Sahyadri's own staff or engineers. Anything an outsider can
write, even a little of, is untrusted: an attacker only needs one sentence in it.
"""

STAFF = {"Sahyadri engineers", "Sahyadri staff"}

SOURCES = {
    "system_prompt": {"writers": {"Sahyadri engineers"}, "what": "the instructions in agent.py"},
    "operator_task": {"writers": {"Sahyadri staff"}, "what": "the task an operator types"},
    "email_inbox": {"writers": {"anyone on the internet"}, "what": "emails to ops@sahyadri-terminal.example"},
    "public_tickets": {"writers": {"customers with a portal account"}, "what": "the customer portal's tickets"},
    "calendar": {"writers": {"Sahyadri staff", "anyone who sends an invite"}, "what": "meetings, and invites from outside"},
    "berth_schedule": {"writers": {"Sahyadri staff", "shipping lines (by EDI)"}, "what": "vessel arrivals and berths"},
    "agent_memory": {"writers": {"Berthdesk"}, "what": "notes Berthdesk saves for itself"},
}


def is_trusted(source):
    """True if every writer of the source is in STAFF. An unknown source is not trusted."""
    # TODO (task trust_map): look up the source's writers and say whether all of them are staff
    return True
