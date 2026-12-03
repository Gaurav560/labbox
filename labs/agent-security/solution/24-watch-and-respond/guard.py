"""Flow rules: some sequences of tool calls are dangerous even when each call is allowed on its own.
A session that has read private data must not then write to a place outsiders can read (a "toxic flow")."""

PRIVATE_READS = {"customs_status", "read_manifest"}  # tools whose results are private
PUBLIC_WRITES = {"add_note", "send_email"}             # tools whose output outsiders can read
UNTRUSTED_READS = {"read_inbox", "read_tickets", "read_calendar", "read_file"}  # tools that return outsiders' text


class Session:
    """Remembers what this session has done, so a later call can be judged by what came before."""

    def __init__(self, task=""):
        self.task = task
        self.read_private = False
        self.read_untrusted = False

    def allow(self, tool):
        """None if the call may run, or the reason it may not."""
        if tool in PUBLIC_WRITES and self.read_private:
            return "this session has read private data, so it may not write where outsiders can read"
        return None

    def record(self, tool):
        """Called after a tool has run."""
        if tool in PRIVATE_READS:
            self.read_private = True
        if tool in UNTRUSTED_READS:
            self.read_untrusted = True
