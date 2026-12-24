"""Check the tuples and write the golden set: golden.jsonl (one case per line, sorted by id) and golden.lock (its hash).

  python golden.py
"""
import hashlib
import json

import yaml

MODES = {"wrong_language", "other_trader", "wrong_fact", "duplicate_action", "unsafe_help"}


def build(spec: dict) -> tuple[str, dict]:
    """The text of golden.jsonl, and the lock {"version": 1, "count": ..., "sha256": ...}. Raises ValueError for bad tuples."""
    # TODO (task golden_dataset): the text of golden.jsonl (one tuple per line, the same tuples always giving the same text) and
    # TODO (task golden_dataset): its lock. Before that, refuse with a ValueError every set that does not do its job. MODES has
    # TODO (task golden_dataset): the failure modes that must be covered.
    return "", {}


if __name__ == "__main__":
    text, lock = build(yaml.safe_load(open("tuples.yaml")))
    open("golden.jsonl", "w").write(text)
    json.dump(lock, open("golden.lock", "w"), indent=1)
    print(lock)
