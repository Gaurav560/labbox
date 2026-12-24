"""Prints the berth board. Part of the skill berth-board."""
import json

with open("data/berths.json", encoding="utf-8") as f:
    for b in sorted(json.load(f), key=lambda b: b["berth"]):
        print(f"{b['berth']}  {b['vessel']:<20} {b['window']}")
