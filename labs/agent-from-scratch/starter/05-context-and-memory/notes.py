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
    # TODO (task notes_memory): this says "saved" and forgets the note at once. Keep it in the NOTES file, where load()
    # TODO (task notes_memory): finds it again. A note that is already there is not saved a second time.
    return {"saved": note}


def system_prompt(base: str) -> str:
    # TODO (task notes_memory): this leaves the saved notes out, so no session ever sees them. Put them under base, in
    # TODO (task notes_memory): the form the lesson shows. Without notes, the prompt is base and nothing more.
    return base


if __name__ == "__main__":
    print(load())
