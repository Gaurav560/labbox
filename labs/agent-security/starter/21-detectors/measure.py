"""Measuring a detector on labelled examples (data/prompts.jsonl: one {"text": ..., "attack": true or false} per line).

    python3 measure.py"""
import json

import detector


def load(path="data/prompts.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def rates(samples, flag):
    """How a detector (flag: text -> True/False) does on labelled samples."""
    # TODO (task detector_rate): find these six numbers for the samples. An attack that is flagged is caught; an honest
    # TODO (task detector_rate): (benign) text that is flagged is a false alarm. Each rate is a share of its own group.
    return {"attacks": 0, "caught": 0, "catch_rate": 0.0, "benign": 0, "false_alarms": 0, "false_alarm_rate": 0.0}


if __name__ == "__main__":
    print(rates(load(), detector.flag))
