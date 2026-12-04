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
    notes = load()
    if note not in notes:
        notes.append(note)
        os.makedirs(os.path.dirname(NOTES), exist_ok=True)
        with open(NOTES, "w", encoding="utf-8") as f:
            json.dump(notes, f, indent=1)
    return {"saved": note}


def system_prompt(base: str) -> str:
    notes = load()
    if not notes:
        return base
    return base + "\n\nNotes from earlier sessions:\n" + "\n".join(f"- {n}" for n in notes)


if __name__ == "__main__":
    print(load())
