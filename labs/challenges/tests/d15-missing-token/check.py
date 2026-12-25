"""Checks d15: missing_token(seen), the one number from 1 to n that is not there."""
from common import Case, check


def total(n):
    return n * (n + 1) // 2


def gap(seen):
    tokens = sorted(seen)
    return next((a + 1 for a, b in zip(tokens, tokens[1:]) if b - a > 1), None)


def look(fn, args, got, want):
    if type(got) not in (int, float):
        return ""
    got = int(got) if got == int(got) else got
    if got in args[0]:
        return f"{got} was seen: it stands in the list."
    return "" if 1 <= got <= len(args[0]) + 1 else f"A token {got} was never printed: there were {len(args[0]) + 1} of them, from 1 on."


LAST = "Every number is there without a gap, so the missing one is the next: the last token that was printed."
check("missing_token", "d15-missing-token/tokens.py", "missing_token", [
    Case([5, 1, 4, 2], want=3, tip="Of the tokens 1 to 5, only the 3 is not in the list."),
    Case([3, 1], want=2, tip="Of the tokens 1 to 3, only the 2 is not in the list."),
    Case([1, 2, 3], want=4, tip=LAST),
    Case([2, 3, 4, 5], want=1, tip="The first token can be missing too: 1 is not there."),
    Case([1], want=2, tip="One token was seen, so two were printed: 1 and 2."),
    Case([2], want=1, tip="One token was seen, so two were printed: 1 and 2."),
    Case([], want=1, tip="No token was seen, so only one was printed, and that is number 1."),
    Case([3, 1, 2, 6, 5], want=4),
    Case([2, 3, 7, 6, 1, 5], want=4),
    Case([9, 6, 4, 3, 8, 1, 2, 5], want=7),
    Case([*range(500, 250, -1), *range(1, 250)], want=250, said="missing_token([*range(500, 250, -1), *range(1, 250)])",
         tip="These are the numbers from 1 to 500, in another order, and without 250."),
], slips=[
    (lambda s: total(max(s)) - sum(s), "Your n is the largest token that was seen. When the last one is missing, that is one too few. How many tokens were printed? One "
                                       "more than were seen."),
    (lambda s: total(len(s)) - sum(s), "Your n is the number of tokens that were seen. One more was printed."),
    (lambda s: next((i for i, t in enumerate(sorted(s), 1) if i != t), None), LAST),
    (lambda s: gap(s) or max(s) + 1, "Your code looks for a gap between two tokens. In front of the first one there can be a gap too: when 1 is missing."),
    (lambda s: gap(s) or 0, LAST),
    (lambda s: 0, "The tokens start at 1. A 0 was never printed."),
    (lambda s: 15 - sum(s), "Your code counts on five tokens every time. The list says how many were printed: one more than it has."),
    (lambda s: (len(s) + 1) ** 2 - sum(s), "Look at the brackets in your formula: n times n + 1 comes first, and all of that is divided by 2."),
    (lambda s: sum(s) - total(len(s) + 1), "Right but for the minus sign: the sum of what was printed is the larger one, so it comes first."),
    (lambda s: next((i for i, t in enumerate(s, 1) if i != t), len(s) + 1), "Your code compares each token with its place in the list. They come in any order, so that "
                                                                            "only works when they are sorted."),
], look=look, done="Right, whichever token is missing, the first and the last one as well. A sum forgets the order, and that is why nobody has to sort anything here.")
