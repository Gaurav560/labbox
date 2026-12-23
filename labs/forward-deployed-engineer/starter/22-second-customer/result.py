"""Did the pilot reach its goal? Pune's pilot claims since go-live, measured with chapter 1's rule. Run it with: python result.py"""
import csv
from datetime import datetime

FMT = "%Y-%m-%d %H:%M"
BASELINE_DAYS, TARGET_DAYS = 12.2, 5  # days to decide a two-wheeler email claim: chapter 3's goal
MINUTES_BEFORE = 35  # an adjuster's work on one claim: the estimate from the first meeting (chapter 1)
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
    claims = load_claims()
    decided = [c for c in claims if c["decided_at"]]  # chapter 1's rule: open claims are left out of the average
    print(f"before:         {BASELINE_DAYS} days, about {MINUTES_BEFORE} minutes. The goal: {TARGET_DAYS} days")
    print(f"since go-live:  {summary(decided)}")
    for draft in ("pay", "refer"):
        print(f"   draft {draft:<6}  {summary([c for c in decided if c['draft'] == draft])}")
    for c in claims:
        if not c["decided_at"]:
            print(f"still open:     {c['claim_id']}, {days_between(c['received_at'], EXPORTED_AT):.0f} days old")
