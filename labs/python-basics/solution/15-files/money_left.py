# Chapter 15: how much may you still spend? Two files know the answer together.
import json

from file_tools import read_totals


def money_left(budgets_path, month_path):
    with open(budgets_path) as f:
        budgets = json.load(f)
    spent = read_totals(month_path)
    left = {}
    for category, budget in budgets.items():
        left[category] = round(budget - spent.get(category, 0), 2)
    return left
