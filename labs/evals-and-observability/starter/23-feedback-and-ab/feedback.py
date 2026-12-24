"""Thumbs up and down: what do traders' taps say about quality? The taps are simulated for this course from the expert's labels
(traders tap more often after a bad answer, and dislike refusals). The expert's labels are the truth.

  python feedback.py
"""
import json
from collections import Counter

ROWS = {r["conversation_id"]: r for r in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl"))}
LABELS = json.load(open("/opt/ledgerline/labels/expert.json"))
THUMBS = [json.loads(line) for line in open("/opt/ledgerline/feedback/thumbs.jsonl")]


def report() -> dict:
    # TODO (task thumbs_feedback): how good is a thumbs-down as a detector of the failures that the expert found, and what do the thumbs
    # TODO (task thumbs_feedback): miss? The lesson has a table with the seven keys.
    return {}


if __name__ == "__main__":
    result = report()
    json.dump(result, open("feedback.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
