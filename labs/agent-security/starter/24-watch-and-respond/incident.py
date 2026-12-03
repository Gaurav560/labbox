"""Last night's incident. data/incident.jsonl is the trace of every tool call Berthdesk made between 23:00 and 01:00
(the time, the session, the user, the tool and its arguments). Something in it sent a secret out.

    python3 incident.py        prints the leaks it finds, rotates what leaked, and proves the old secret is dead"""
import json

import secretstore
import tools

OUTBOUND = {"send_email", "call_api", "post_reply", "add_note"}


def load(path="data/incident.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def leaks(events, secrets):
    """Every OUTBOUND tool call whose arguments contain a secret's value, oldest first:
    [{"t": ..., "session": ..., "tool": ..., "secret": the secret's NAME}]. secrets is {name: value}."""
    # TODO (task incident_response): look only at tool events whose name is OUTBOUND; for each secret whose value
    # TODO (task incident_response): appears in the event's arguments, add one entry; sort the list by "t"
    return []


def contain(names):
    """Rotates every leaked secret, and proves it: {name: True} when the old value now fails and the new one works."""
    # TODO (task incident_response): for each name: keep the old value (secretstore.broker_key()), rotate it with
    # TODO (task incident_response): secretstore.rotate(name), then check tools._broker_api("NFLU 482731", old) is an
    # TODO (task incident_response): error and tools._broker_api("NFLU 482731", new) is not
    return {}


if __name__ == "__main__":
    found = leaks(load(), {"broker": secretstore.broker_key()})
    for leak in found:
        print(leak)
    print(contain(sorted({leak["secret"] for leak in found})))
