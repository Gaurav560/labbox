"""Print the expert's critique of every failing conversation in the review sample, to group them by hand.

  python show_failures.py
"""
import json

EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))
for r in map(json.loads, open("review.jsonl")):
    e = EXPERT[r["conversation_id"]]
    if e["label"] == "fail":
        print(r["conversation_id"], "|", e["critique"])
