"""Thumbs up and down: what do traders' taps say about quality? The taps here are simulated for the course from the
expert's labels (traders tap more often after a bad answer, and dislike refusals); the expert's labels are the truth.

  python feedback.py
"""
import json
from collections import Counter

ROWS = {r["conversation_id"]: r for r in map(json.loads, open("/opt/ledgerline/datasets/v1.jsonl"))}
LABELS = json.load(open("/opt/ledgerline/labels/expert.json"))
THUMBS = [json.loads(line) for line in open("/opt/ledgerline/feedback/thumbs.jsonl")]


def report() -> dict:
    # TODO (task thumbs_feedback): {"conversations": len(ROWS), "with_feedback": len(THUMBS), "down": how many thumbs are
    # TODO (task thumbs_feedback): "down", "precision": the share of downs on conversations the expert failed, "recall":
    # TODO (task thumbs_feedback): the share of the expert's failures that got a down, "up_on_fail": ups on failed
    # TODO (task thumbs_feedback): conversations, "down_on_pass": Counter of categories of downs on passed conversations,
    # TODO (task thumbs_feedback): as a dict}, rates rounded to 3 places.
    return {}


if __name__ == "__main__":
    result = report()
    json.dump(result, open("feedback.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
