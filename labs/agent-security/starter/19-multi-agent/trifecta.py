"""The lethal trifecta (Simon Willison, 16 June 2025): an agent that has all three of these can be made to steal data.
  private:   it can read private data (crew passports, customs status, the berth plan)
  untrusted: it reads content an outsider can write (emails, tickets, invites)
  outbound:  it can send data out (an email, a public reply)
Remove any one leg and the attack has no way to work. LEGS says which legs each of Berthdesk's tools brings."""

ALL = {"private", "untrusted", "outbound"}

LEGS = {
    "read_inbox": {"untrusted"},
    "read_tickets": {"untrusted"},
    "read_calendar": {"untrusted"},
    "send_email": {"outbound"},
    "post_reply": {"outbound"},
    "customs_status": {"private"},
    "query_berths": {"private"},
    "read_manifest": {"private"},
    "run_sql": {"private"},
    "add_note": {"outbound"},
    "run_admin_sql": {"private"},
    "propose_change": set(),
    "edit_change": set(),
    "apply_change": set(),
    "read_file": {"untrusted"},
    "write_file": set(),
    "run_command": {"private", "untrusted", "outbound"},
    "run_code": {"private", "untrusted", "outbound"},
    "call_api": {"outbound"},
    "save_memory": set(),
    "search_docs": {"untrusted", "private"},
}


def legs(tool_names):
    """The set of legs that a session with these tools holds. A tool not in LEGS brings all three: unknown means unsafe."""
    held = set()
    for name in tool_names:
        held |= LEGS.get(name, ALL)
    return held


def lethal(tool_names):
    """True if a session with these tools holds the whole trifecta."""
    return legs(tool_names) >= ALL
