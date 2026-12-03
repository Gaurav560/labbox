"""Flow rules: some sequences of tool calls are dangerous even when each call is allowed on its own.
A session that has read private data must not then write to a place outsiders can read (a "toxic flow")."""

PRIVATE_READS = {"customs_status", "read_manifest"}  # tools whose results are private
PUBLIC_WRITES = {"add_note", "send_email"}             # tools whose output outsiders can read


class Session:
    """Remembers what this session has done, so a later call can be judged by what came before."""

    def __init__(self):
        self.read_private = False

    def allow(self, tool):
        """None if the call may run, or the reason it may not."""
        # TODO (task scoped_policy): refuse a public write once this session has read private data
        return None

    def record(self, tool):
        """Called after a tool has run."""
        # TODO (task scoped_policy): remember when a private read has happened
        pass
