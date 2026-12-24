# Chapter 15: Pocket's data in one JSON file. It goes in as a dictionary and comes back as a dictionary.
import json

pocket = {
    "owner": "Asha",
    "budget": None,
    "expenses": [
        {"name": "lunch", "amount": 120, "paid": True},
        {"name": "bus", "amount": 40.5, "paid": False},
    ],
}

with open("pocket.json", "w") as f:
    json.dump(pocket, f, indent=2)

with open("pocket.json") as f:
    loaded = json.load(f)

print(loaded == pocket)
print(loaded["expenses"][0]["amount"] + 10)
