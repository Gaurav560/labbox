# Chapter 15: a function with yield hands out its values one at a time, and waits in between.
import csv


def rows(path):
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            print("  reading:", row["date"], row["category"])
            yield row


for row in rows("expenses.csv"):
    if row["category"] == "bills":
        print("The first bill:", row["amount"])
        break
