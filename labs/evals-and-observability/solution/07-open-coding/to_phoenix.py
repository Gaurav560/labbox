"""The same hundred conversations on a shared screen: send them to Phoenix, and read the labels back.

  python to_phoenix.py           send the conversations, and set up the label "verdict"
  python to_phoenix.py labels    print the labels that people gave in Phoenix
"""
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone

import httpx

PROJECT = "review"
SPEAKER = {"user": "TRADER", "tool": "TOOL RESULT", "assistant": "LEDGERLINE"}
VERDICT = {"name": "verdict", "type": "CATEGORICAL", "optimization_direction": "MAXIMIZE",
           "values": [{"label": "pass", "score": 1}, {"label": "fail", "score": 0}]}
phoenix = httpx.Client(base_url="http://phoenix:6006", timeout=60)


def number(conversation_id: str) -> str:
    """The same conversation always gets the same id: that is how a label finds its way back to it."""
    return hashlib.sha256(conversation_id.encode()).hexdigest()


def as_span(row: dict, when: datetime) -> dict:
    """One conversation as one span: the trader's messages are the input, the whole conversation is the output."""
    said = [(SPEAKER[m["role"]], m["content"]) for m in row["messages"] if m["role"] in SPEAKER and m["content"]]
    return {"name": row["conversation_id"], "span_kind": "CHAIN", "status_code": "OK",
            "context": {"trace_id": number(row["conversation_id"])[:32], "span_id": number(row["conversation_id"])[:16]},
            "start_time": when.isoformat(), "end_time": when.isoformat(),
            "attributes": {"input.value": "\n\n".join(text for who, text in said if who == "TRADER"),
                           "output.value": "\n\n".join(f"{who}: {text}" for who, text in said),
                           "metadata": {"trader": row["trader_id"]}}}


def send(rows: dict, queue: list[str]) -> None:
    phoenix.post("/v1/projects", json={"name": PROJECT}).raise_for_status()
    now = datetime.now(timezone.utc)  # Phoenix lists the newest first, so the first of the queue gets the latest time
    spans = [as_span(rows[cid], now - timedelta(minutes=n)) for n, cid in enumerate(queue)]
    phoenix.post(f"/v1/projects/{PROJECT}/spans", json={"data": spans}).raise_for_status()
    config = phoenix.get("/v1/annotation_configs/verdict")
    if config.status_code == 404:
        config = phoenix.post("/v1/annotation_configs", json=VERDICT)
    phoenix.put(f"/v1/projects/{PROJECT}/annotation_configs", json={"annotation_config_ids": [config.json()["data"]["id"]]}).raise_for_status()
    print(f"{len(spans)} conversations are in the project {PROJECT} now.")


def labels(queue: list[str]) -> None:
    names = {number(cid)[:16]: cid for cid in queue}
    answer = phoenix.get(f"/v1/projects/{PROJECT}/span_annotations", params={"span_ids": list(names), "limit": 1000})
    given = answer.raise_for_status().json()["data"]
    print(f"{len(given)} labels")
    for label in given:
        print(names[label["span_id"]], label["annotator_kind"], label["result"]["label"], label["result"]["explanation"] or "")


if __name__ == "__main__":
    dataset = {row["conversation_id"]: row for row in map(json.loads, open("dataset.jsonl"))}
    hundred = [row["conversation_id"] for row in map(json.loads, open("review.jsonl"))]
    there = phoenix.get(f"/v1/projects/{PROJECT}").status_code == 200
    if sys.argv[1:] == ["labels"]:
        labels(hundred) if there else print("Send the conversations first: python to_phoenix.py")
    else:
        print(f"The project {PROJECT} is there already, with its labels.") if there else send(dataset, hundred)
