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
    failed = {cid for cid, label in LABELS.items() if label["label"] == "fail"}
    downs = [t for t in THUMBS if t["thumb"] == "down"]
    return {"conversations": len(ROWS), "with_feedback": len(THUMBS), "down": len(downs),
            "precision": round(sum(t["conversation_id"] in failed for t in downs) / len(downs), 3),
            "recall": round(len({t["conversation_id"] for t in downs} & failed) / len(failed), 3),
            "up_on_fail": sum(t["thumb"] == "up" and t["conversation_id"] in failed for t in THUMBS),
            "down_on_pass": dict(Counter(ROWS[t["conversation_id"]]["category"] for t in downs
                                         if t["conversation_id"] not in failed))}


if __name__ == "__main__":
    result = report()
    json.dump(result, open("feedback.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
