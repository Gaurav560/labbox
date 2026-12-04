"""How often each failure mode happens in the review sample.

  python count_modes.py
"""
import json

import yaml


def count(taxonomy: dict) -> dict:
    # TODO (task failure_taxonomy): {"modes": {name: number of conversations}, most frequent first (ties by name), "failures":
    # TODO (task failure_taxonomy): the number of conversations in all modes, "share": {name: its share of the failures,
    # TODO (task failure_taxonomy): rounded to 3 places}}.
    return {}


if __name__ == "__main__":
    result = count(yaml.safe_load(open("taxonomy.yaml")))
    json.dump(result, open("counts.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
