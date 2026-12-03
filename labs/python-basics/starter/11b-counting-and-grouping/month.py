# Chapter 12: counting and grouping. Run it: python3 month.py
from collections import Counter, defaultdict

categories = ["food", "travel", "food", "bills", "food", "travel"]

# Counting the chapter 9 way: a dict and .get
counts = {}
for c in categories:
    counts[c] = counts.get(c, 0) + 1
print(counts)

# Counting with Counter
tally = Counter(categories)
print(tally)
print(tally["food"], tally["cinema"])
print(tally.most_common(2))

# Grouping with defaultdict
groups = defaultdict(list)
groups["food"].append("lunch")
groups["food"].append("dinner")
groups["travel"].append("auto")
print(dict(groups))
