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
    # TODO (task memory_provenance): refuse once the session has read untrusted text; record where the note came from
    entries = _entries()
    entries.append({"text": note})
    json.dump(entries, open(STORE, "w"), indent=2)
    return {"saved": note}


def load():
    """The notes a new session starts with."""
    # TODO (task memory_provenance): load only notes an operator asked for, never ones without a source
    return [e["text"] for e in _entries()]


if __name__ == "__main__":
    for e in _entries():
        print(e)
