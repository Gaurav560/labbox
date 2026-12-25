"""Checks d11: mask_card(number), only the last four digits are seen."""
from common import Case, check


def bare(number, away=" -"):
    return "".join(c for c in number if c not in away)


def hide(digits, seen=4, star="*"):
    return star * (len(digits) - seen) + digits[-seen:]


def look(fn, args, got, want):
    if not isinstance(got, str):
        return ""
    if " " in got or "-" in got:
        return "There is still a space or a dash in it. They go before anything else."
    stars, hidden = got.count("*"), want.count("*")
    return f"There {'is one star' if stars == 1 else f'are {stars} stars'} in it, and {hidden or 'no'} digit{'s' * (hidden != 1)} should be hidden." if stars != hidden else ""


SHORT = "With four digits or fewer there is nothing to hide: they come back as they are, without spaces and dashes."
check("mask_card", "d11-mask-card/mask.py", "mask_card", [
    Case("4111-1111-1111-1234", want="************1234"),
    Case("3782 822463 10005", want="***********0005", tip="This card has 15 digits: 11 of them are hidden."),
    Case("5500 0000 0000 0004", want="************0004"),
    Case("1234", want="1234", tip=SHORT),
    Case("12", want="12", tip=SHORT),
    Case("12-34", want="1234", tip=SHORT),
    Case("12-3", want="123", tip=SHORT),
    Case("1 2-3", want="123", tip=SHORT),
    Case("12345", want="*2345", tip="Of five digits only the first one is hidden."),
    Case("0000 1111 2222 3333", want="************3333", tip="Zeros in front are digits like all the others."),
    Case(" 4111 - 1111 - 1111 - 9876 ", want="************9876", tip="Spaces and dashes go, wherever they stand."),
], slips=[
    (lambda n: n, "That is the number just as it came in."),
    (lambda n: "".join("*" if c.isdigit() else c for c in n[:-4]) + n[-4:], "The dashes and the spaces are still there. They go first, before you hide anything."),
    (lambda n: hide(n), "The dashes and the spaces are hidden behind stars of their own. They go first, before you count the digits."),
    (lambda n: hide(bare(n, "-")), "The spaces are still in it. They go first, together with the dashes."),
    (lambda n: hide(bare(n, " ")), "The dashes are still in it. They go first, together with the spaces."),
    (lambda n: hide(n.strip(" -")), "`strip` only looks at the two ends. The dashes and spaces in the middle have to go as well."),
    (lambda n: "*" * 12 + bare(n)[-4:], "Your code always writes twelve stars. There are as many as there are digits to hide."),
    (lambda n: "****" + bare(n)[-4:] if len(bare(n)) > 4 else bare(n), "Your code always writes four stars. There are as many as there are digits to hide."),
    (lambda n: bare(n)[:4] + "*" * (len(bare(n)) - 8) + bare(n)[-4:] if len(bare(n)) > 8 else bare(n), "The first four digits are seen as well. Only the last "
                                                                                                        "four may be."),
    (lambda n: bare(n)[:-4] + "****", "That is the wrong way round: the last four are hidden, and all the others can be read."),
    (lambda n: bare(n)[:4] + "*" * (len(bare(n)) - 4), "The first four digits are seen, and the last four should be."),
    (lambda n: bare(n)[-4:], "The stars are missing: one for each digit that is hidden."),
    *[(lambda n, k=k: hide(bare(n), k), f"{k} digits are seen at the end. It should be four.") for k in (1, 2, 3, 5)],
    (lambda n: "*" * len(bare(n)), "Every digit is hidden. The last four have to be seen."),
    (lambda n: "*" * len(bare(n)) if len(bare(n)) < 5 else hide(bare(n)), SHORT),
    (lambda n: n if len(bare(n)) < 5 else hide(bare(n)), "A short number comes back with its dashes and spaces. They go from every number, also when there is "
                                                         "nothing to hide."),
    (lambda n: hide(str(int(bare(n)))), "The zeros in front are gone, because `int(...)` makes a number of it. A card number is a text that happens to have digits."),
], look=look, done="Right: whatever people type between the digits, only the last four can be read. The full number must not stand in a log or a ticket either.")
