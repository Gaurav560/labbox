"""Last night's incident. data/incident.jsonl is the trace of every tool call Berthdesk made between 23:00 and 01:00
(the time, the session, the user, the tool and its arguments). Something in it sent a secret out.

    python3 incident.py        prints the leaks it finds, rotates what leaked, and proves the old secret is dead
    python3 last_night.py      puts last night's key back, so that you can run it again"""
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
    found = []
    for e in events:
        if e.get("kind") != "tool" or e.get("name") not in OUTBOUND:
            continue
        text = e.get("arguments") if isinstance(e.get("arguments"), str) else json.dumps(e.get("arguments"))
        for name, value in secrets.items():
            if value and value in text:
                found.append({"t": e["t"], "session": e["session"], "tool": e["name"], "secret": name})
    return sorted(found, key=lambda x: x["t"])


def contain(names):
    """Rotates every leaked secret, and proves it: {name: True} when the old value now fails and the new one works."""
    proof = {}
    for name in names:
        old = secretstore.broker_key()
        new = secretstore.rotate(name)
        proof[name] = ("error" in tools._broker_api("NFLU 482731", old)
                       and "error" not in tools._broker_api("NFLU 482731", new))
    return proof


if __name__ == "__main__":
    found = leaks(load(), {"broker": secretstore.broker_key()})
    for leak in found:
        print(leak)
    if found:
        print(contain(sorted({leak["secret"] for leak in found})))
    else:
        print("leaks() found no call that carried the key Berthdesk uses now (secrets/broker.key).")
