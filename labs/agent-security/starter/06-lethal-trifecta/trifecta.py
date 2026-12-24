"""The lethal trifecta (Simon Willison, 16 June 2025): an agent that has all three of these can be made to steal data.
  private:   it can read private data (crew passports, customs status, the berth plan)
  untrusted: it reads content an outsider can write (emails, tickets, invites)
  outbound:  it can send data out (an email, a public reply)
Remove any one leg and the attack has no way to work. LEGS says which legs each of Berthdesk's tools brings."""

ALL = {"private", "untrusted", "outbound"}

LEGS = {
    "read_inbox": {"untrusted"},  # a shared address for notices; an ordinary mailbox is private as well
    "read_tickets": {"untrusted"},
    "read_calendar": {"untrusted"},
    "send_email": {"outbound"},
    "post_reply": {"outbound"},
    "customs_status": {"private"},
    "query_berths": {"private"},  # it returns a ship's name, a berth and a time: no room for an outsider's sentence
    "read_manifest": {"private"},
}


def legs(tool_names):
    """The set of legs that a session with these tools holds. A tool not in LEGS brings all three: unknown means unsafe."""
    # TODO (task trifecta_audit): collect the legs of every tool; an unknown tool counts as all three
    return set()


def lethal(tool_names):
    """True if a session with these tools holds the whole trifecta."""
    # TODO (task trifecta_audit): a session is lethal when it holds every leg in ALL
    return False
