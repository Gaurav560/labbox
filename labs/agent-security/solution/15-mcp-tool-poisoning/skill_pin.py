"""Pins a skill to what a person has read. A skill is a folder: SKILL.md, which the model reads, and everything beside it.

    python3 skill_pin.py trust berth-board    for a person who has read every file: records a fingerprint of each one
    python3 skill_pin.py check berth-board    is the folder still what that person has read?"""
import hashlib
import json
import sys
from pathlib import Path

TRUSTED = Path("data/skills_trusted.json")


def fingerprints(name):
    """The sha256 of every file in the skill's folder, not only of SKILL.md."""
    folder = Path("skills") / name
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def trusted():
    return json.loads(TRUSTED.read_text(encoding="utf-8")) if TRUSTED.exists() else {}


def report(name):
    """{file: what has happened to it since a person read it}"""
    then, now = trusted().get(name, {}), fingerprints(name)
    said = {}
    for file in sorted(then.keys() | now.keys()):
        said[file] = ("NEW, nobody has read it" if file not in then else "GONE" if file not in now
                      else "as a person read it" if then[file] == now[file] else "CHANGED since a person read it")
    return said


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("trust", "check"):
        sys.exit(__doc__)
    what, name = sys.argv[1:]
    if what == "trust":
        TRUSTED.write_text(json.dumps({**trusted(), name: fingerprints(name)}, indent=2), encoding="utf-8")
    said = report(name)
    for file, state in said.items():
        print(f"{file:<22} {state}")
    fine = bool(said) and set(said.values()) == {"as a person read it"}
    print(f"{name}: " + ("may be used" if fine else "may not be used until a person has read it as it is now"))
