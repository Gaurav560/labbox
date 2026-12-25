"""Checks d19: human_time(seconds), 1h 2m 5s."""
import re

from common import Case, check


def write(seconds, units=((3600, "h"), (60, "m"), (1, "s")), glue=" ", zero="0s", low=0, show=bool):
    """human_time, with a slip in it. show: which numbers are written."""
    if seconds < low:
        raise ValueError
    out = []
    for size, unit in units:
        n, seconds = divmod(seconds, size)
        if show(n):
            out.append(f"{n}{unit}")
    return glue.join(out) or zero


def parts(s):
    return s // 3600, s % 3600 // 60, s % 60


def join(*pairs):
    return " ".join(f"{n}{u}" for n, u in pairs if n) or "0s"


def from_the_first(seconds):
    """Zero parts are left out in front only."""
    h, m, s = parts(seconds)
    return f"{h}h {m}m {s}s" if h else f"{m}m {s}s" if m else f"{s}s"


def look(fn, args, got, want):
    if isinstance(got, str) and "." in got:
        return "`/` makes a number with a decimal point. `//` gives a whole one, and `%` gives what is left over."
    if isinstance(got, str) and "  " in got.strip():
        return "There are two spaces between the parts, and one is enough."
    if isinstance(got, str) and (odd := re.search(r"[^\w\s.-]", got)):
        return f"There is a `{odd[0]}` in it. Only one space stands between the parts."
    if isinstance(got, str) and re.search(r"[a-z]{2}", got):
        return "The units are one letter each, right behind the number: h, m and s."
    if isinstance(got, str) and want != "0s" and re.search(r"\b0[hms]", got):
        return "There is a part in it that is zero. Such a part is left out, wherever it stands."
    if isinstance(got, str) and re.search(r"\b0\d", got):
        return "The numbers have no zero in front here: 1h, and not 01h."
    if isinstance(got, str) and want in ("10h 5s", "10m") and got != want and "0" not in got[:3]:
        return "10 ends with a 0, and so 0h and 0m stand inside of 10h and 10m as well. Look at the number, and not at the text."
    return ""


NEGATIVE = "Nothing takes less than no time. Look at that first: raise a ValueError."
check("human_time", "d19-duration/duration.py", "human_time", [
    Case(3725, want="1h 2m 5s"),
    Case(59, want="59s"),
    Case(3600, want="1h", tip="An hour exactly: the parts that are zero are left out."),
    Case(120, want="2m", tip="Two minutes exactly: the parts that are zero are left out."),
    Case(3605, want="1h 5s", tip="There are no minutes in it, so they are left out."),
    Case(60, want="1m", tip="60 seconds are one minute."),
    Case(1, want="1s"),
    Case(61, want="1m 1s"),
    Case(3599, want="59m 59s", tip="One second is missing to a whole hour."),
    Case(0, want="0s", tip="Every part is zero here, and an empty text would say nothing. So this one is 0s."),
    Case(90000, want="25h", tip="Hours go on after 24: there are no days here."),
    Case(86400, want="24h", tip="Hours go on after 24: there are no days here."),
    Case(36005, want="10h 5s"),
    Case(600, want="10m"),
    Case(45296, want="12h 34m 56s"),
    Case(-1, want=ValueError, tip=NEGATIVE),
    Case(-3600, want=ValueError, tip=NEGATIVE),
], slips=[
    (str, "That is the number of seconds just as it came in, as a text."),
    (lambda s: write(s, show=lambda n: True), "Parts that are zero are left out: an hour exactly is just 1h."),
    (from_the_first, "Your code writes a zero that stands behind another part. Every part that is zero is left out, wherever it stands."),
    (lambda s: write(s, zero=""), "For 0 seconds nothing is left to write. That one is 0s."),
    (lambda s: write(s, ((86400, "d"), (3600, "h"), (60, "m"), (1, "s"))), "There are no days here: the hours go on after 24."),
    (lambda s: write(s % 86400 if s >= 0 else s), "The hours begin again at 24. They have to go on: 90000 seconds are 25h."),
    (lambda s: write(s, low=1), "0 seconds is no mistake. Only a negative number raises the error."),
    (lambda s: join((parts(s)[0], "h"), (s // 60, "m"), (s % 60, "s")) if s >= 0 else write(s), "Your minutes still have the hours in them. Take the hours out first, and "
                                                                                               "make minutes from what is left."),
    (lambda s: write(s, glue=""), "There is a space missing between the parts."),
    (lambda s: write(s, glue=", "), "Only one space stands between the parts, and no comma."),
    (lambda s: f"{s}s" if 0 <= s <= 60 else write(s), "60 seconds are a minute already. Look at the sign in your comparison."),
    (lambda s: write(s, ((1440, "h"), (60, "m"), (1, "s"))), "An hour has 60 minutes, and your code takes 24 of them."),
    (lambda s: " ".join(reversed(write(s).split())), "The right parts, from the back to the front. The hours come first."),
], look=look, done="Right: whole hours, no zero parts, and nonsense is refused. That is what a dashboard needs: a number that is read at one glance.")
