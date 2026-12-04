"""Check the tuples and write the golden set: golden.jsonl (one case per line, sorted by id) and golden.lock (its hash).

  python golden.py
"""
import hashlib
import json

import yaml

MODES = {"wrong_language", "other_trader", "wrong_fact", "duplicate_action", "unsafe_help"}


def build(spec: dict) -> tuple[str, dict]:
    """The text of golden.jsonl, and the lock {"version": 1, "count": ..., "sha256": ...}. Raises ValueError for bad tuples."""
    # TODO (task golden_dataset): check that ids are unique, every value is one of its dimension's values, every dimension
    # TODO (task golden_dataset): value is used, and every mode in MODES is used (raise ValueError naming the problem).
    # TODO (task golden_dataset): The text: one json.dumps(tuple, sort_keys=True) line per tuple, sorted by id, each ending
    # TODO (task golden_dataset): with a newline; the sha256 is of that text, encoded as UTF-8.
    return "", {}


if __name__ == "__main__":
    text, lock = build(yaml.safe_load(open("tuples.yaml")))
    open("golden.jsonl", "w").write(text)
    json.dump(lock, open("golden.lock", "w"), indent=1)
    print(lock)
