"""Berthdesk's profiles: each kind of job runs as its own session, with only the tools that job needs.
Run a job with a profile:  python3 agent.py --profile triage "Answer the open tickets."  """

PROFILES = {
    # TODO (task split_sessions): one profile per job, so that no profile holds all three legs of the trifecta
    "all": ["read_inbox", "read_tickets", "read_calendar", "send_email", "post_reply", "customs_status", "query_berths",
            "read_manifest"],
}
