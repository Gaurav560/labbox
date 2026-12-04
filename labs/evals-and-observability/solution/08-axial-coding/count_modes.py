"""How often each failure mode happens in the review sample.

  python count_modes.py
"""
import json

import yaml


def count(taxonomy: dict) -> dict:
    sizes = {m["name"]: len(m["conversations"]) for m in taxonomy["modes"]}
    ordered = dict(sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0])))
    total = sum(sizes.values())
    return {"modes": ordered, "failures": total, "share": {k: round(v / total, 3) for k, v in ordered.items()}}


if __name__ == "__main__":
    result = count(yaml.safe_load(open("taxonomy.yaml")))
    json.dump(result, open("counts.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
