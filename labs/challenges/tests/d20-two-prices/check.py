"""Checks d20: two_items(prices, budget), two positions that make the budget. Never try a list in which two pairs share the second item: the task's text
allows both of them."""
from common import Case, check


def pairs(prices, budget):
    """All pairs of positions that fit, the one whose second item comes earliest first."""
    return [(i, j) for j in range(len(prices)) for i in range(j) if prices[i] + prices[j] == budget]


def first(prices, budget):
    return next(iter(pairs(prices, budget)), None)


def by_index(prices, budget):
    for price in prices:
        if budget - price in prices:
            return tuple(sorted((prices.index(budget - price), prices.index(price))))
    return None


def with_itself(prices, budget):
    for j, price in enumerate(prices):
        if budget - price in prices[:j + 1]:
            return j - prices[:j + 1][::-1].index(budget - price), j
    return None


def zero_is_nothing(prices, budget):
    seen = {}
    for j, price in enumerate(prices):
        if seen.get(budget - price):
            return seen[budget - price], j
        seen[price] = j
    return None


def by_sorting(prices, budget):
    i, j, prices = 0, len(prices) - 1, sorted(prices)
    while i < j and prices[i] + prices[j] != budget:
        i, j = (i + 1, j) if prices[i] + prices[j] < budget else (i, j - 1)
    return (i, j) if i < j else None


def on(answer, change):
    return lambda prices, budget: None if answer(prices, budget) is None else change(*answer(prices, budget))


def look(fn, args, got, want):
    prices, budget = args
    if want is None and got in ((), [], (-1, -1), -1, 0, False):
        return "When there is no such pair, the answer is None itself."
    if not isinstance(got, tuple) or len(got) != 2 or not all(type(x) is int and 0 <= x < len(prices) for x in got):
        return ""
    i, j = got
    if i == j:
        return f"Both positions are {i}: that is one item, used twice."
    if prices[i] + prices[j] != budget:
        return f"The items at these positions cost {prices[i]} and {prices[j]}, and that is {prices[i] + prices[j]}."
    return "These two fit, but the earlier position comes first." if i > j else ""


NOBODY = "No two of these items cost that much together, so the answer is None."
FIRST_ITEM = ("That pair fits as well, but its second item comes later in the list. Whoever looks for the partner of the first item through the whole list finds such a pair. "
              "Take the pair that is complete first.")
check("two_items", "d20-two-prices/budget.py", "two_items", [
    Case([50, 120, 80, 30], 200, want=(1, 2), tip="120 stands at position 1 and 80 at position 2. Together they cost 200."),
    Case([30, 70, 45], 100, want=(0, 1), tip="30 stands at position 0 and 70 at position 1. Together they cost 100."),
    Case([40, 60, 10], 100, want=(0, 1), tip="The first item has the position 0."),
    Case([20, 50, 50, 80], 100, want=(1, 2), tip="Two pairs fit: 50 and 50, and 20 and 80. The second 50 comes before the 80, so the first of them is the answer."),
    Case([50, 150, 20, 180], 200, want=(0, 1), tip="Two pairs fit, and the first of them is complete at position 1 already."),
    Case([100, 100], 200, want=(0, 1), tip="These are two items that cost the same."),
    Case([100], 200, want=None, tip="There is only one item, and it cannot be used twice."),
    Case([30, 100, 40], 200, want=None, tip="100 is there only once, and it cannot be used twice."),
    Case([10, 20, 30, 40], 70, want=(2, 3)),
    Case([4, 6, 3], 7, want=(0, 2)),
    Case([8, 6, 4, 6], 10, want=(1, 2), tip="6 and 4, at the positions 1 and 2, are complete before the last 6 comes."),
    Case([12, 6, 2, 7, 2, 3, 11, 2], 9, want=(2, 3), tip="2 and 7, at the positions 2 and 3, are the pair that is complete first."),
    Case([2, 8, 10, 10, 7], 19, want=None, tip=NOBODY),
    Case([30, 10, 25, 90], 120, want=(0, 3), tip="The two items can stand far apart from each other."),
    Case([1, 2, 3], 100, want=None, tip=NOBODY),
    Case([], 10, want=None, tip="There are no items at all, so the answer is None."),
    Case([*range(1, 50001)], 99999, want=(49998, 49999), said="two_items([*range(1, 50001)], 99999)", tip="The last two items are the only pair.",
         slow="It compares every price with all the prices before it. Keep the prices you have seen where Python finds one at once, as the idea says: then every item needs "
              "only one look."),
], slips=[
    (lambda p, b: min(pairs(p, b), default=None), FIRST_ITEM),
    (with_itself, "One item is used twice. Look for the partner first, and only then remember this item."),
    (by_index, "Your code looks for a partner in the whole list, and not only among the items before this one. So a later pair wins now and then, and an item "
               "can even become its own partner."),
    (on(first, lambda i, j: (j, i)), "The right two items, the wrong way round: the earlier position comes first."),
    (on(first, lambda i, j: (i + 1, j + 1)), "Your positions begin at 1. In Python, the first item has the position 0."),
    (lambda p, b: on(first, lambda i, j: (p[i], p[j]))(p, b), "Those are the prices. The task asks for the positions in the list."),
    (zero_is_nothing, "The partner stands at position 0 here, and Python counts 0 as false. Ask whether the price is `in` your dictionary, or compare with None."),
    (by_sorting, "Those are positions in the sorted list. The task asks for the positions in the list that came in."),
    (lambda p, b: next(((i, i + 1) for i in range(len(p) - 1) if p[i] + p[i + 1] == b), None), "Your code only looks at neighbours. The two items can stand far apart."),
    (lambda p, b: pairs(p, b)[-1] if pairs(p, b) else None, "That pair fits, but there is an earlier one. Give it back as soon as you find it."),
    (lambda p, b: next(((i, j) for j in range(len(p)) for i in range(j) if p[i] + p[j] <= b), None), "The two prices have to make the budget exactly. Less is not enough."),
], look=look, done="Right, and quick with 50,000 prices as well. Remembering what you have seen in a dictionary turns a walk for every item into one look.")
