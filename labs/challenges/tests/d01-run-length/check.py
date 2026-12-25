"""Checks d01: squeeze(text), run-length encoding."""
from collections import Counter
from itertools import groupby

from common import Case, check


def runs(text):
    return [(c, len(list(g))) for c, g in groupby(text)]


def write(pairs):
    return "".join(f"{c}{n}" for c, n in pairs)


def upto(most, text):
    return write((c, min(most, n - i)) for c, n in runs(text) for i in range(0, n, most))


def look(fn, args, got, want):
    if isinstance(got, str) and got and want.startswith(got):
        return f"The end is missing: {want[len(got):]} has to follow."
    return "The right letters and numbers, but not in the right order." if isinstance(got, str) and sorted(got) == sorted(want) else ""


check("squeeze", "d01-run-length/squeeze.py", "squeeze", [
    Case("AAAABBBCCD", want="A4B3C2D1"),
    Case("AABAA", want="A2B1A2", tip="The second group of A is a run of its own."),
    Case("ZZZZ", want="Z4"),
    Case("x", want="x1", tip="One character alone is a run as well, with the count 1."),
    Case("ababa", want="a1b1a1b1a1", tip="Every character here is a run of its own, with the count 1."),
    Case("A" * 12, want="A12", tip="Twelve of the same are one run, and its count has two digits."),
    Case("", want="", tip="An empty text has no runs, so there is nothing to write."),
    Case("aaAA", want="a2A2", tip="Small and capital letters are different characters."),
    Case("OK   OK", want="O1K1 3O1K1", tip="A space is a character like any other: the three in the middle are a run."),
    Case("  -", want=" 2-1", tip="A space is a character like any other, at the start as well."),
    Case("9999900", want="9502", tip="Digits are characters too: five of 9, and then two of 0."),
    Case("B" * 120 + "C", want="B120C1", said='squeeze("B" * 120 + "C")', tip="A run can be long, and its count can have three digits."),
], slips=[
    (lambda t: t, "That is the text just as it came in."),
    (lambda t: write(runs(t)[:-1]), "The last run is missing. No other character comes after it, so nothing tells your code to write it: that has to "
                                    "happen once more, after the loop."),
    (lambda t: write(runs(t)[:-1] + [(c, 1) for c, _ in runs(t)[-1:]]), "The last run gets the count 1, however long it is. It needs the count that your code kept for it."),
    (lambda t: "".join(f"{n}{c}" for c, n in runs(t)), "The right pairs, the wrong way round: first the character, and then its count."),
    (lambda t: write(Counter(t).items()), "That counts a character in the whole text. A run ends where another character comes, and the same one can have "
                                          "a second run further on."),
    (lambda t: write((c, n if n > 1 else "") for c, n in runs(t)), "The count is missing where a character stands alone. It is a run too, and gets a 1."),
    (lambda t: write((c, n - 1) for c, n in runs(t)), "Every count is one too small: the first character of a run counts as well."),
    (lambda t: write((c, n + 1) for c, n in runs(t)), "Every count is one too big: look at the number that your count starts with."),
    (lambda t: write((c, 1 + sum(m - 1 for _, m in runs(t)[:i + 1])) for i, (c, _) in enumerate(runs(t))),
     "Your count goes on from one run into the next. With every new run it has to start again."),
    (lambda t: write(runs(t)[:1]), "Only the first run is there. A `return` or a `break` inside the loop ends the work after one run."),
    (lambda t: write(runs(t.upper())), "Your code makes all letters big. Small and capital letters are different characters: leave them as they are."),
    (lambda t: write((c, n) for c, n in runs(t) if c != " "), "The spaces are missing. A space is a character like any other."),
    (lambda t: write(runs(t.strip())), "The spaces at the ends are missing. A space is a character like any other."),
    (lambda t: upto(9, t), "One run can have a count of two digits: twelve of the same stay together."),
], look=look, done="Right: the last run is there too, and a run of 12 stays one run. Fax machines squeeze a page the same way, with long runs of white and short runs "
        "of black.")
