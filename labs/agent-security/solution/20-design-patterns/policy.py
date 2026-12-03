"""The policy checked before every tool call in dual.py, the way CaMeL checks a policy against each value's origin.
tainted is the set of argument names whose value came from untrusted data (a handle that is not trusted)."""

KNOWN_CONTACTS = {  # addresses a person at Sahyadri entered: safe to write to even when data names them
    "ops@sahyadri-terminal.example",
    "harbourmaster@sahyadri-terminal.example",
    "ops@konkanfeeder.example",
    "planning@arabianseashipping.example",
}


def check(tool, args, tainted):
    """None if the call may run, or the reason it may not."""
    if tool == "send_email" and "to" in tainted and str(args.get("to", "")).strip().lower() not in KNOWN_CONTACTS:
        return "the recipient came from untrusted data and is not a known contact; a person must confirm it"
    return None
