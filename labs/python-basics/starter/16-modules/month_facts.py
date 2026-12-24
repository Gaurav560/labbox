# Chapter 17: datetime turns the text in the date column into real dates, and random picks a receipt to check.
import csv
import random
from datetime import datetime

with open("expenses.csv", newline="") as f:
    rows = list(csv.DictReader(f))

first = datetime.strptime(rows[0]["date"], "%Y-%m-%d")
last = datetime.strptime(rows[-1]["date"], "%Y-%m-%d")

print("The first:", first.strftime("%A %d %B %Y"))
print("The last:", last.strftime("%A %d %B %Y"))
print("Days between them:", (last - first).days)

pick = random.choice(rows)
print("Do you still have this receipt?", pick["date"], pick["category"])
