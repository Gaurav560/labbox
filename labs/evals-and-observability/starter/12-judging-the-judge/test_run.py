"""The one run on the test split: freeze your judge (its instructions, by hash), run it on the first 30 test answers with
the real model (about 10,000 tokens of your daily budget), and measure it. Change the judge after this, and the test
split no longer tells you anything new about it.

  python test_run.py
"""
import hashlib
import json
import os

from openai import OpenAI

import judge
from metrics import ITEMS, judge_metrics

TEST = sorted(i for i, x in ITEMS.items() if x["split"] == "test")[:30]


def main():
    # TODO (task frozen_test_run): fix which judge this is (a hash of its instructions), let it judge every TEST answer once,
    # TODO (task frozen_test_run): with the same call as main() in judge.py, and measure it with judge_metrics. Write the two
    # TODO (task frozen_test_run): files that the lesson describes, and print the metrics.
    pass


if __name__ == "__main__":
    main()
