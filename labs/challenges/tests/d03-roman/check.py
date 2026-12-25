"""Checks d03: to_roman(n), Roman numerals for 1 to 3999."""
import ast
import re

from common import Case, check, nodes

TABLE = {1000: "M", 900: "CM", 500: "D", 400: "CD", 100: "C", 90: "XC", 50: "L", 40: "XL", 10: "X", 9: "IX", 5: "V", 4: "IV", 1: "I"}
PAIRS = (4, 9, 40, 90, 400, 900)


def write(n, table=TABLE, once=False, stop=0, low=1, high=3999):
    """The numeral of n, with a slip in it. once: every symbol at most one time. stop=1: goes on only while more is left than the value."""
    if not low <= n <= high:
        raise ValueError
    out = ""
    for value, symbol in table.items():
        while n >= value + stop:
            out += symbol
            n -= value
            if once:
                break
    return out


def without(*values):
    return {v: s for v, s in TABLE.items() if v not in values}


def look(fn, args, got, want):
    for both in nodes(fn, ast.BoolOp):
        numbers = {c.value for c in ast.walk(both) if isinstance(c, ast.Constant)}
        if want is ValueError and isinstance(both.op, ast.And) and numbers & {0, 1} and numbers & {3999, 4000}:
            return "No number is below 1 and above 3999 at the same time, so your question is never true. Join its two halves with `or`."
    strange = isinstance(got, str) and re.search("I[LCDM]|V[XLCDM]|X[DM]|L[CDM]|DM", got)
    if strange:
        return f"{strange[0]} is none of the six pairs in the idea. 950, for example, is CM and then L."
    many = isinstance(got, str) and isinstance(want, str) and re.search(r"(.)\1{3}", got)
    return f"{many[0]}: the same letter never comes four times in a row. A pair takes its place." if many else ""


OUTSIDE = "Look at n first: anything below 1 or above 3999 is refused."
check("to_roman", "d03-roman/roman.py", "to_roman", [
    Case(1994, want="MCMXCIV"),
    Case(58, want="LVIII"),
    Case(4, want="IV"),
    Case(2026, want="MMXXVI"),
    Case(944, want="CMXLIV"),
    Case(499, want="CDXCIX", tip="400 is CD, 90 is XC and 9 is IX."),
    Case(3999, want="MMMCMXCIX", tip="3999 is the last number that still belongs to the range."),
    Case(1, want="I", tip="1 is the first number of the range."),
    # every digit in every place, for answers with a table for each
    *[Case(n, want=numeral) for n, numeral in ((110, "CX"), (222, "CCXXII"), (333, "CCCXXXIII"), (444, "CDXLIV"), (505, "DV"), (555, "DLV"), (666, "DCLXVI"),
                                               (777, "DCCLXXVII"), (888, "DCCCLXXXVIII"), (999, "CMXCIX"), (1500, "MD"), (3000, "MMM"))],
    Case(0, want=ValueError, tip=f"The Romans had no sign for 0. {OUTSIDE}"),
    Case(4000, want=ValueError, tip=OUTSIDE),
    Case(-7, want=ValueError, tip=f"A negative number is outside of the range too. {OUTSIDE}"),
], slips=[
    (lambda n: write(n, without(*PAIRS)), "The same letter never comes four times in a row. For 4, 9, 40, 90, 400 and 900 there are the pairs from the idea."),
    *[(lambda n, v=v: write(n, without(v)), f"One of the six pairs is missing: the one for {v}.") for v in PAIRS],
    (lambda n: write(n, once=True), "Every symbol stands there once at most. It can come up to three times: write it as long as it still fits."),
    (lambda n: write(n, stop=1), "A value that is exactly as big as what is left still fits. Look at the sign in your comparison."),
    (lambda n: write(n, dict(reversed(TABLE.items()))), "Your code begins with the smallest value, and I always fits. Begin with the largest."),
    (lambda n: write(n, high=3998), "3999 is the last number that still belongs to the range."),
    (lambda n: write(n, low=2), "1 is the first number of the range, so it is allowed."),
], look=look, done="Right, from 1 to 3999, and nothing outside slips through. The Romans needed only seven letters for all of that.")
