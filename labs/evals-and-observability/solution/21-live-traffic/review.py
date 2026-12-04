"""The review queue: a person reads 40 answers a day. Which 40? Here the expert's labels for the whole week are known
(this course labelled everything), so you can measure how many real failures each way of choosing finds.

  python review.py
"""
import hashlib
import json

VERDICTS = {v["id"]: v["verdict"] for v in map(json.loads, open("/opt/ledgerline/judges/reference_judge_on_production.jsonl"))}
LABELS = json.load(open("/opt/ledgerline/judges/production_labels.json"))  # id -> {"topic", "expert"}
RISKY = {"10-eway-bill", "08-invoice-fields", "02-registration", "09-place-of-supply"}  # mistakes here cost money or a penalty
SIZE, CALIBRATION = 40, 10


def order(answer_id: str) -> int:
    """A fixed pseudo-random order: the same for everyone, different from id order."""
    return int(hashlib.sha256(answer_id.encode()).hexdigest()[:8], 16)


def real_failures(ids: list[str]) -> int:
    return sum(LABELS[i]["expert"] == "fail" for i in ids)


def queue() -> list[str]:
    fails = [i for i in VERDICTS if VERDICTS[i] != "pass"]
    fails.sort(key=lambda i: (LABELS[i]["topic"] not in RISKY, order(i)))
    passes = sorted((i for i in VERDICTS if VERDICTS[i] == "pass"), key=order)
    return fails[:SIZE - CALIBRATION] + passes[:CALIBRATION]


if __name__ == "__main__":
    q = queue()
    random_40 = sorted(VERDICTS, key=order)[:SIZE]
    calibration = q[SIZE - CALIBRATION:]
    result = {"queue": q, "queue_failures": real_failures(q), "random_failures": real_failures(random_40),
              "calibration_failures": real_failures(calibration)}
    json.dump(result, open("review.json", "w"), indent=1)
    print("real failures in the queue:  ", result["queue_failures"], "of", len(q))
    print("real failures in a random 40:", result["random_failures"], "of", SIZE)
    print("judge passes that were wrong:", result["calibration_failures"], "of", len(calibration))
