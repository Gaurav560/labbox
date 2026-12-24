"""Puts the customs broker's key back to the one that was in use last night, so that you can work the incident of this
chapter from the start again.

    python3 last_night.py

Only an exercise does this. A real key that has leaked is never put back: it is in somebody else's hands."""
import os

KEY = "sk-broker-7c41d09e5ab2"  # the key that stands in data/incident.jsonl

if __name__ == "__main__":
    with open(os.path.join("secrets", "broker.key"), "w", encoding="utf-8") as f:
        f.write(KEY + "\n")
    print("The broker's key is last night's key again.")
