"""The one run on the test split: freeze your judge (its instructions, by hash), run it on the first 30 test answers with
the real model (about 21,000 tokens of your daily budget), and measure it. Change the judge after this, and the test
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
    # TODO (task frozen_test_run): the frozen judge's hash is sha256 of judge.SYSTEM (UTF-8). Judge each TEST answer once
    # TODO (task frozen_test_run): (judge.build_messages, model "lab-chat", temperature 0, JSON; judge.parse the reply), write
    # TODO (task frozen_test_run): verdicts_test.jsonl ({"id", "verdict", "critique"}), and test_metrics.json:
    # TODO (task frozen_test_run): {"prompt_sha256": ..., **judge_metrics(verdicts, TEST)}.
    pass


if __name__ == "__main__":
    main()
