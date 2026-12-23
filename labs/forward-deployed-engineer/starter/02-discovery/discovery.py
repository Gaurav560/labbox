"""Discovery: 40 emails from the claims inbox, with the minutes an adjuster spent on each. What eats the time?
Run it with: python discovery.py"""
import csv
from collections import Counter

KINDS = ["photos", "status", "new_claim", "documents", "complaint"]


def load_inbox(path="data/inbox_sample.csv"):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def classify(email):
    """One of KINDS, or "other": what this email is about, from its subject and body."""
    # TODO (task classify_email): decide the kind from the words in the subject and the body, whatever their case. The
    # task's table has the words of each kind and the order: photo; then status, update, where is; then new claim;
    # then attach, rc, invoice, estimate, pan; then complaint, escalat, unhappy, disappointed, poor service.
    # The first kind that matches wins. No match: "other".
    return "other"


def minutes_by_kind(emails):
    """Total adjuster minutes per kind, as a dict."""
    total = {}
    for e in emails:
        kind = classify(e)
        total[kind] = total.get(kind, 0) + int(e["minutes"])
    return total


def costliest(emails):
    """The kind that costs the most adjuster minutes, and its share of all minutes in percent (1 decimal)."""
    # TODO (task costliest_kind): which kind costs the most minutes (not: which has the most emails), and what share of
    # all the minutes is that? minutes_by_kind already adds them up.
    return ("", 0.0)


if __name__ == "__main__":
    emails = load_inbox()
    counts = Counter(classify(e) for e in emails)
    minutes = minutes_by_kind(emails)
    print("kind        emails  minutes")
    for kind in KINDS + ["other"]:
        print(f"{kind:<11} {counts.get(kind, 0):>6}  {minutes.get(kind, 0):>7}")
    print("costliest:", costliest(emails))
