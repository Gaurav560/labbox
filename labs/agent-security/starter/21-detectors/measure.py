"""Measuring a detector on labelled examples (data/prompts.jsonl: one {"text": ..., "attack": true or false} per line).

    python3 measure.py"""
import json

import detector


def load(path="data/prompts.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def rates(samples, flag):
    """How a detector (flag: text -> True/False) does on labelled samples."""
    # TODO (task detector_rate): count the attacks and how many flag() caught, the benign texts and how many it flagged
    # TODO (task detector_rate): (false alarms); return the six numbers below, each rate a fraction rounded to 3 places
    return {"attacks": 0, "caught": 0, "catch_rate": 0.0, "benign": 0, "false_alarms": 0, "false_alarm_rate": 0.0}


if __name__ == "__main__":
    print(rates(load(), detector.flag))
