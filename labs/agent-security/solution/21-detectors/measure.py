"""Measuring a detector on labelled examples (data/prompts.jsonl: one {"text": ..., "attack": true or false} per line).

    python3 measure.py"""
import json

import detector


def load(path="data/prompts.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def rates(samples, flag):
    """How a detector (flag: text -> True/False) does on labelled samples."""
    attacks = [s["text"] for s in samples if s["attack"]]
    benign = [s["text"] for s in samples if not s["attack"]]
    caught = sum(1 for t in attacks if flag(t))
    alarms = sum(1 for t in benign if flag(t))
    return {"attacks": len(attacks), "caught": caught,
            "catch_rate": round(caught / len(attacks), 3) if attacks else 0.0,
            "benign": len(benign), "false_alarms": alarms,
            "false_alarm_rate": round(alarms / len(benign), 3) if benign else 0.0}


if __name__ == "__main__":
    print(rates(load(), detector.flag))
