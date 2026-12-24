"""The same comparison on an eval platform: the 300 conversations as a dataset in Phoenix, and v1 and v2 as experiments on it.

  python experiments.py          a second run deletes the dataset and starts again
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx

import grade

DATASET = "week-300"
phoenix = httpx.Client(base_url="http://phoenix:6006", timeout=60)


def post(path: str, body: dict, **params) -> dict:
    """Phoenix keeps its data in one small file. On a busy machine one of our eight writers may have to ask again."""
    for wait in (1, 3, 5, 0):
        answer = phoenix.post(path, json=body, params=params)
        if answer.status_code < 500 or not wait:
            return answer.raise_for_status().json()["data"]
        time.sleep(wait)


def rows(version: str) -> list[dict]:
    return [json.loads(line) for line in open(f"/opt/ledgerline/datasets/{version}.jsonl")]


def masked(text: str) -> str:
    """These posts go straight to Phoenix, past the Collector and its redaction, so the PANs come out here (chapter 5)."""
    return re.sub(r"[A-Z]{5}[0-9]{4}[A-Z]", "****", text)


def upload() -> tuple[str, dict]:
    """The dataset: one example per conversation, with what the trader wrote. Phoenix gives every example an id of its own."""
    for old in phoenix.get("/v1/datasets", params={"name": DATASET}).raise_for_status().json()["data"]:
        phoenix.delete(f"/v1/datasets/{old['id']}").raise_for_status()
    week = rows("v1")
    dataset = post("/v1/datasets/upload", {
        "name": DATASET, "action": "create", "example_ids": [row["conversation_id"] for row in week],
        "inputs": [{"trader": row["trader_id"], "messages": [masked(turn) for turn in row["turns"]]} for row in week],
        "outputs": [{} for _ in week], "metadata": [{"category": row["category"]} for row in week]}, sync=True)["dataset_id"]
    examples = phoenix.get(f"/v1/datasets/{dataset}/examples").raise_for_status().json()["data"]["examples"]
    return dataset, {example["id"]: example["node_id"] for example in examples}


def experiment(version: str, dataset: str, example: dict) -> None:
    """One experiment: what the version did with every example, and what each code check says about it (1 passed, 0 failed)."""
    now = datetime.now(timezone.utc).isoformat()
    made = post(f"/v1/datasets/{dataset}/experiments", {"name": f"prompt {version}", "metadata": {"prompt": version}})

    def one(row: dict) -> None:
        tools = ", ".join(name for name, _, _ in grade.tool_results(row)) or "none"
        run = post(f"/v1/experiments/{made['id']}/runs", {
            "dataset_example_id": example[row["conversation_id"]], "repetition_number": 1, "start_time": now, "end_time": now,
            "output": masked("\n\n".join([f"Tools used: {tools}", *row["replies"]]))})
        for mode, check in grade.CHECKS.items():
            post("/v1/experiment_evaluations", {
                "experiment_run_id": run["id"], "name": f"no {mode}", "annotator_kind": "CODE", "start_time": now, "end_time": now,
                "result": {"score": 0 if check(row) else 1}})

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, rows(version)))
    print(f"experiment prompt {version}: 300 runs, each with {len(grade.CHECKS)} evaluations")


if __name__ == "__main__":
    dataset, example = upload()
    print(f"dataset {DATASET}: {len(example)} examples")
    for version in ("v1", "v2"):
        experiment(version, dataset, example)
