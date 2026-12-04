"""The transition failure matrix: for each failing conversation, the last step Ledgerline took before it failed (its last
tool, or "start" if it used none) against the failure mode.

  python transitions.py
"""
import json

import yaml


def matrix(taxonomy: dict, rows: dict) -> dict:
    # TODO (task transition_matrix): {last step: {mode: count}}: for every conversation in every mode, the last step is the
    # TODO (task transition_matrix): last name in rows[conversation]["tools"], or "start" when the list is empty.
    return {}


if __name__ == "__main__":
    rows = {r["conversation_id"]: r for r in map(json.loads, open("dataset.jsonl"))}
    result = matrix(yaml.safe_load(open("taxonomy.yaml")), rows)
    json.dump(result, open("transitions.json", "w"), indent=1)
    for step, modes in sorted(result.items()):
        print(f"{step:18}", "  ".join(f"{m}={n}" for m, n in sorted(modes.items())))
