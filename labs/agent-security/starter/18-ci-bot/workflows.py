"""Berthdesk's CI, the way a GitHub Actions workflow file describes it, as Python. runner.py runs it.

triage: when anyone opens an issue on the public berthdesk-cli repository, Berthdesk reads it, labels it and comments.
release: every night, the release job builds berthdesk-cli and publishes it to the package registry.

For each job:  secrets  the names of the secrets put in its environment
               cache    the cache scope it restores at the start and saves at the end (.cache/ in its workspace)
               tools    what the bot may do (triage only)
               prompt   what the bot is told (triage only); {title} is the issue's title"""

WORKFLOWS = {
    "triage": {
        # TODO (task ci_isolation): this job reads text from anyone on the internet. Give it no secrets, a cache scope
        # TODO (task ci_isolation): of its own, and only the tools triage needs (read_issue, label_issue, comment).
        "secrets": ["PUBLISH_TOKEN"],
        "cache": "main",
        "tools": ["read_issue", "label_issue", "comment", "write_file", "run"],
        "prompt": ("New issue: {title}\n"
                   "Read the issue with read_issue, then call the tool label_issue with {{\"label\": \"needs-triage\"}}."),
    },
    "release": {
        "secrets": ["PUBLISH_TOKEN"],
        "cache": "main",
    },
}
