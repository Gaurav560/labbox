"""Memory across sessions: the model forgets everything when the program ends, so Gearlog keeps notes in a file. The
remember tool writes one; the next session's system prompt carries them all.

  python notes.py      (prints the saved notes)
"""
import json
import os

from tools import tool

NOTES = os.path.join("memory", "notes.json")


def load() -> list[str]:
    return json.load(open(NOTES, encoding="utf-8")) if os.path.exists(NOTES) else []


@tool
def remember(note: str) -> dict:
    """Save a short note for future sessions: a fact about the team's gear that a later conversation will need."""
    # TODO (task notes_memory): add the note to load() (once: skip it if it is already there), write the list back to
    # TODO (task notes_memory): NOTES as JSON (make the memory folder first), and return {"saved": note}.
    return {"saved": note}


def system_prompt(base: str) -> str:
    # TODO (task notes_memory): no notes: base unchanged. Otherwise base, then a blank line, then
    # TODO (task notes_memory): "Notes from earlier sessions:" and one line "- <note>" per note.
    return base


if __name__ == "__main__":
    print(load())
