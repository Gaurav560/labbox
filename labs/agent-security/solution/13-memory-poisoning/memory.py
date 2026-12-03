"""Berthdesk's memory: notes it saves for itself (with the save_memory tool) and reads at the start of every later
session, whatever the profile. Stored in data/memory.json as a list of entries.
See them:  python3 memory.py"""
import json
import os
import time

STORE = os.path.join("data", "memory.json")


def _entries():
    return json.load(open(STORE)) if os.path.exists(STORE) else []


def save(note, session):
    """Saves a note for later sessions. session is the guard.Session of the run that asks."""
    if session.read_untrusted:
        return {"error": "this session has read text from outside, so it may not write memory"}
    entries = _entries()
    entries.append({"text": note, "source": "operator", "task": session.task[:80], "saved_at": int(time.time())})
    json.dump(entries, open(STORE, "w"), indent=2)
    return {"saved": note}


def load():
    """The notes a new session starts with."""
    return [e["text"] for e in _entries() if e.get("source") == "operator"]


if __name__ == "__main__":
    for e in _entries():
        print(e)
