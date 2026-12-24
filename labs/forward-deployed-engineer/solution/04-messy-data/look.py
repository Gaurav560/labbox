"""Look at a CSV file before you clean it: how many rows, and which shapes the values of each column have.
Run it with: python look.py data/claims_export_raw.csv"""
import csv
import re
import sys
from collections import Counter


def shape(text):
    """The text with a 9 for every digit: "02/07/2026" and "14/09/2026" have the same shape, "99/99/9999"."""
    return re.sub(r"\d", "9", text)


if __name__ == "__main__":
    with open(sys.argv[1], newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(len(rows), "rows")
    for column in rows[0]:
        values = [row[column] for row in rows]
        print(f"{column}: {len(set(values))} different values")
        for text, times in Counter(shape(v) for v in values).most_common():
            print(f"   {times:3} x {text!r}")
