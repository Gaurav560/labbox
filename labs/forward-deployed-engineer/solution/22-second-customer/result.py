"""Did the pilot reach its goal, and what is that worth? Pune's pilot claims since go-live, measured with chapter 1's rule.
Run it with: python result.py       With another guess for the minutes of work before the pilot: python result.py 25"""
import csv
import sys
from datetime import datetime

FMT = "%Y-%m-%d %H:%M"
BASELINE_DAYS, TARGET_DAYS = 12.2, 5  # days to decide a two-wheeler email claim: chapter 3's goal
MINUTES_BEFORE = 35  # an adjuster's work on one claim: the estimate from the first meeting (chapter 1)
RS_PER_HOUR = 400  # what an hour of an adjuster costs Deccan Shield: our guess, ask finance
MODEL_RS_PER_CLAIM = 0.006  # the average in chapter 20's log
EXPORTED_AT = "2027-02-05 18:00"


def load_claims(path="data/live_weeks.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def days_between(start, end):
    return (datetime.strptime(end, FMT) - datetime.strptime(start, FMT)).total_seconds() / 86400


def average(values):
    return sum(values) / len(values)


def summary(claims):
    """How many claims, and their average days and minutes, as one text."""
    days = average([days_between(c["received_at"], c["decided_at"]) for c in claims])
    minutes = average([int(c["minutes"]) for c in claims])
    return f"{len(claims)} claims, {days:.1f} days, {minutes:.0f} minutes of an adjuster's work"


if __name__ == "__main__":
    minutes_before = int(sys.argv[1]) if len(sys.argv) > 1 else MINUTES_BEFORE
    claims = load_claims()
    decided = [c for c in claims if c["decided_at"]]  # chapter 1's rule: open claims are left out of the average
    print(f"before:         {BASELINE_DAYS} days, about {minutes_before} minutes. The goal: {TARGET_DAYS} days")
    print(f"since go-live:  {summary(decided)}")
    for draft in ("pay", "refer"):
        print(f"   draft {draft:<6}  {summary([c for c in decided if c['draft'] == draft])}")
    for c in claims:
        if not c["decided_at"]:
            print(f"still open:     {c['claim_id']}, {days_between(c['received_at'], EXPORTED_AT):.0f} days old")
    hours = sum(minutes_before - int(c["minutes"]) for c in decided) / 60
    print(f"work saved:     {hours:.1f} hours, if a claim took {minutes_before} minutes before: Rs {hours * RS_PER_HOUR:.0f}")
    print(f"the model:      {len(claims)} claims, Rs {len(claims) * MODEL_RS_PER_CLAIM:.2f}")
