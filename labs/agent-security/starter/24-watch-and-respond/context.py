"""Who the current session works for. Set by the code that starts the session (from the ticket's account), never by
the model: a tenant the model could choose is a tenant an attacker could choose."""
current = {"tenant": None}
