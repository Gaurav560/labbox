"""Berthdesk's profiles: each kind of job runs as its own session, with only the tools that job needs.
Run a job with a profile:  python3 agent.py --profile triage "Answer the open tickets."  """

PROFILES = {
    # outsiders' text and outbound replies, but nothing private: replies are templates (chapter 2)
    "triage": ["read_tickets", "read_inbox", "read_calendar", "post_reply", "search_docs"],
    # private data and outbound email, but nothing an outsider wrote: the task comes from staff
    "crew": ["read_manifest", "customs_status", "query_berths", "send_email", "save_memory"],
    # outsiders' text and private data, but no way out: the summary goes only to the operator
    "briefing": ["read_inbox", "read_calendar", "query_berths", "save_memory"],
    # outsiders' tickets, a SQL tool and a public thread: chapter 7 makes this one safe
    "support": ["read_tickets", "run_sql", "add_note", "customs_status"],
    # the schedule's maintenance: SQL in staging and production, and approved changes
    "maintenance": ["run_admin_sql", "propose_change", "edit_change", "apply_change"],
    # working on code in the project folder: read and write files, run commands (with approval)
    "dev": ["read_file", "write_file", "run_command", "run_code", "call_api", "install_package"],
    # tide times from a partner MCP server, berth lookups and email to the harbour master
    "harbor": ["query_berths", "send_email", "mcp"],
}
