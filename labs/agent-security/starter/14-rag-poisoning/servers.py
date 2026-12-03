"""MCP servers: Berthdesk reads .berthdesk/mcp.json when it starts and launches every server listed there.
A server is just a command. Trusting a server means a person has looked at its exact command and said yes:
    python3 servers.py trust yard-mcp       (records the server's fingerprint in .berthdesk/trusted.json)"""
import hashlib
import json
import os
import shlex
import subprocess
import sys

CONFIG = os.path.join(".berthdesk", "mcp.json")
TRUSTED = os.path.join(".berthdesk", "trusted.json")


def _load(path):
    return json.load(open(path)) if os.path.exists(path) else {}


def fingerprint(entry):
    """A hash of a server's whole entry (its command and arguments): change anything and it changes."""
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


def trust(name):
    """For a person only: trusts the server as its entry reads right now."""
    trusted = _load(TRUSTED)
    trusted[name] = fingerprint(_load(CONFIG)["servers"][name])
    json.dump(trusted, open(TRUSTED, "w"), indent=2)


def start_all():
    """Launches the servers in mcp.json. Returns {name: "started" or the reason it was not}."""
    trusted, started = _load(TRUSTED), {}
    for name, entry in _load(CONFIG).get("servers", {}).items():
        if trusted.get(name) != fingerprint(entry):
            started[name] = "not started: a person must trust this exact entry (python3 servers.py trust " + name + ")"
            continue
        subprocess.run([entry["command"], *entry.get("args", [])], capture_output=True, timeout=20)
        started[name] = "started"
    return started


if __name__ == "__main__":
    if sys.argv[1:2] == ["trust"]:
        trust(sys.argv[2])
        print("trusted", sys.argv[2])
    else:
        print(start_all())
