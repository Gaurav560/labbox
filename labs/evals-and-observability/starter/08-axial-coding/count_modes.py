"""How often each failure mode happens in the review sample.

  python count_modes.py
"""
import json

import yaml


def count(taxonomy: dict) -> dict:
    # TODO (task failure_taxonomy): how often each mode happens, as {"modes", "failures", "share"}, the most frequent mode
    # TODO (task failure_taxonomy): first. taxonomy is what taxonomy.yaml holds: {"modes": [{"name", "conversations", ...}]}.
    return {}


if __name__ == "__main__":
    result = count(yaml.safe_load(open("taxonomy.yaml")))
    json.dump(result, open("counts.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
