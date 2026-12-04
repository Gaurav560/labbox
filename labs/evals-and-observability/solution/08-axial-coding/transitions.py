"""The transition failure matrix: for each failing conversation, the last step Ledgerline took before it failed (its last
tool, or "start" if it used none) against the failure mode.

  python transitions.py
"""
import json

import yaml


def matrix(taxonomy: dict, rows: dict) -> dict:
    out: dict[str, dict[str, int]] = {}
    for mode in taxonomy["modes"]:
        for cid in mode["conversations"]:
            tools = rows[cid]["tools"]
            step = tools[-1] if tools else "start"
            out.setdefault(step, {})
            out[step][mode["name"]] = out[step].get(mode["name"], 0) + 1
    return out


if __name__ == "__main__":
    rows = {r["conversation_id"]: r for r in map(json.loads, open("dataset.jsonl"))}
    result = matrix(yaml.safe_load(open("taxonomy.yaml")), rows)
    json.dump(result, open("transitions.json", "w"), indent=1)
    for step, modes in sorted(result.items()):
        print(f"{step:18}", "  ".join(f"{m}={n}" for m, n in sorted(modes.items())))
