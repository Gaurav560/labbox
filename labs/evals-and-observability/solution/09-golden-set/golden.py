"""Check the tuples and write the golden set: golden.jsonl (one case per line, sorted by id) and golden.lock (its hash).

  python golden.py
"""
import hashlib
import json

import yaml

MODES = {"wrong_language", "other_trader", "wrong_fact", "duplicate_action", "unsafe_help"}


def build(spec: dict) -> tuple[str, dict]:
    """The text of golden.jsonl, and the lock {"version": 1, "count": ..., "sha256": ...}. Raises ValueError for bad tuples."""
    dims, tuples = spec["dimensions"], spec["tuples"]
    ids = [t["id"] for t in tuples]
    if len(set(ids)) != len(ids):
        raise ValueError("two tuples share an id")
    for dim, values in dims.items():
        for t in tuples:
            if t[dim] not in values:
                raise ValueError(f"{t['id']}: {dim} {t[dim]!r} is not one of {values}")
        unused = set(values) - {t[dim] for t in tuples}
        if unused:
            raise ValueError(f"no tuple has {dim} {sorted(unused)}")
    missing = MODES - {t["mode"] for t in tuples}
    if missing:
        raise ValueError(f"no tuple probes {sorted(missing)}")
    text = "".join(json.dumps(t, sort_keys=True, ensure_ascii=False) + "\n" for t in sorted(tuples, key=lambda t: t["id"]))
    return text, {"version": 1, "count": len(tuples), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


if __name__ == "__main__":
    text, lock = build(yaml.safe_load(open("tuples.yaml")))
    open("golden.jsonl", "w").write(text)
    json.dump(lock, open("golden.lock", "w"), indent=1)
    print(lock)
