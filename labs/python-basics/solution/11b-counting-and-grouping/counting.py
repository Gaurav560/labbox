# Chapter 12: counting and grouping. One month of Pocket's expenses.
from collections import Counter, defaultdict

MONTH = [
    {"name": "bus pass", "category": "travel", "amount": 500},
    {"name": "lunch", "category": "food", "amount": 120},
    {"name": "electricity", "category": "bills", "amount": 1450},
    {"name": "auto", "category": "travel", "amount": 90},
    {"name": "dinner", "category": "food", "amount": 300},
    {"name": "phone", "category": "bills", "amount": 599},
    {"name": "movie", "category": "fun", "amount": 250},
    {"name": "lunch", "category": "food", "amount": 120},
    {"name": "groceries", "category": "food", "amount": 2100},
]


def top_categories(expenses, n):
    counts = Counter(e["category"] for e in expenses)
    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return ranked[:n]


def names_by_category(expenses):
    groups = defaultdict(list)
    for e in expenses:
        groups[e["category"]].append(e["name"])
    return dict(groups)
