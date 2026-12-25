"""Checks d18: wrap(text, width), greedy word wrap."""
import ast

from common import Case, check, nodes, show


def lines(text, width, room=0, words=str.split, cut=False, skip=False):
    """wrap, with a slip: room more or less in a line, other words, a long word cut or left out."""
    out = []
    for word in words(text):
        if len(word) > width and skip:
            continue
        while cut and len(word) > width:
            out.append(word[:width])
            word = word[width:]
        if out and len(out[-1]) + 1 + len(word) <= width + room and out[-1] != "":
            out[-1] += " " + word
        else:
            out.append(word)
    return out


def lost_words(text, width):
    """The word that does not fit any more is nowhere."""
    out, line = [], ""
    for word in text.split():
        if not line:
            line = word
        elif len(line) + 1 + len(word) <= width:
            line += " " + word
        else:
            out.append(line)
            line = ""
    return out + [line] * bool(line)


def empty_in_front(text, width):
    """A long word at the start leaves an empty line before it."""
    out = lines(text, width)
    return [""] * bool(out and len(out[0]) > width) + out


def look(fn, args, got, want):
    if any(getattr(n, "id", "") == "textwrap" for n in nodes(fn, ast.Name)):
        return ("`textwrap` cuts words that are longer than a line, cuts at a hyphen, and keeps double spaces. It has a switch for each of the first two: "
                "`break_long_words` and `break_on_hyphens`.")
    text, width = args
    if not isinstance(got, list) or not all(isinstance(line, str) for line in got):
        return ""
    if "" in got:
        return "There is an empty line in your answer. Add a line only when something stands on it: in front of a long word nothing does, and neither for an empty text."
    if any(line != line.strip() for line in got):
        where = "in front of a line" if any(line[:1] == " " for line in got) else "at the end of a line"
        return f"There is a space too many {where}. Spaces stand only between two words."
    long = next((line for line in got if len(line) > width and " " in line), "")
    if long:
        return f"The line {show(long)} has {len(long)} characters, and only {width} fit."
    said = " ".join(got).split()
    lost = next((word for word in text.split() if word not in said), "")
    if lost:
        return f"The word {lost} is cut." if lost in "".join(got).replace(" ", "") else f"The word {lost} is missing."
    return ""


NO_CUT = "A word that is longer than a line stands alone on its line, in one piece."
check("wrap", "d18-sms-wrap/wrap.py", "wrap", [
    Case("Platform 4 changed", 10, want=["Platform 4", "changed"], tip="Platform 4 has exactly 10 characters, so it fits."),
    Case("Train 12627 is late", 12, want=["Train 12627", "is late"]),
    Case("Train 12627 is running late by 20 minutes", 16, want=["Train 12627 is", "running late by", "20 minutes"]),
    Case("Thiruvananthapuram next", 8, want=["Thiruvananthapuram", "next"], tip=NO_CUT),
    Case("To Thiruvananthapuram at 9", 8, want=["To", "Thiruvananthapuram", "at 9"], tip=NO_CUT),
    Case("a  b   c", 3, want=["a b", "c"], tip="However many spaces there are between two words, one is left."),
    Case("Delhi Agra", 9, want=["Delhi", "Agra"], tip="With the space between them, these two have 10 characters, one too many."),
    Case("Delhi Agra now", 9, want=["Delhi", "Agra now"], tip="Delhi and Agra have 10 characters with the space between them, one too many."),
    Case("On time", 7, want=["On time"], tip="With the space these are exactly 7 characters, so all of it fits on one line."),
    Case("Narrow local train", 3, want=["Narrow", "local", "train"], tip=NO_CUT),
    *[Case("Train 12627 to Delhi is late by 20 minutes today", width, want=lines) for width, lines in (
        (9, ["Train", "12627 to", "Delhi is", "late by", "20", "minutes", "today"]), (13, ["Train 12627", "to Delhi is", "late by 20", "minutes today"]),
        (14, ["Train 12627 to", "Delhi is late", "by 20 minutes", "today"]), (23, ["Train 12627 to Delhi is", "late by 20 minutes", "today"]))],
    Case("Late", 4, want=["Late"], tip="The word fits exactly, so it is one line."),
    Case("Super-fast 12 late", 8, want=["Super-fast", "12 late"], tip="Super-fast is one word, and a word is never split, not even at its hyphen."),
    Case("a bc d", 1, want=["a", "bc", "d"], tip="With a width of 1 every word gets a line of its own."),
    Case("Mind the gap", 40, want=["Mind the gap"], tip="All of it fits on one line."),
    Case("", 10, want=[], tip="There are no words, so there are no lines: an empty list."),
], slips=[
    (lambda t, w: [t], "That is the whole text on one line, whatever the width is."),
    (lambda t, w: lines(t, w, room=-1), "A line that is full to the last character still fits. Look at the sign in your comparison."),
    (lambda t, w: lines(t, w, room=1), "Some lines are one character too long. The space between two words needs a place as well."),
    (lambda t, w: lines(t, w)[:-1], "The last line is missing. No word comes after it, so nothing tells your code to add it: that has to happen once more, after the loop."),
    (empty_in_front, "Before the long word there is an empty line. Add a line only when something stands on it."),
    (lambda t, w: empty_in_front(t, w) or [""], "There is an empty line in your answer. Add a line only when something stands on it: in front of a long word nothing does, "
                                                "and neither for an empty text."),
    (lambda t, w: lines(t, w) or [""], "An empty text has no lines: that is [], and not a line with nothing on it."),
    (lambda t, w: [t[i:i + w] for i in range(0, len(t), w)], "Your code cuts after every `width` characters, in the middle of words too. Go through the text word by word."),
    (lambda t, w: t.split(), "Every word has a line of its own. A line takes as many words as fit."),
    (lambda t, w: [x for x in lines(t, w, words=lambda t: t.split(" ")) if t], '`split(" ")` finds an empty word between two spaces. `split()` with nothing in its brackets '
                                                                              "takes the whole gap at once."),
    (lambda t, w: lines(t, w, cut=True), f"The long word is cut. {NO_CUT}"),
    (lambda t, w: lines(t, w, skip=True), f"The long word is missing. {NO_CUT}"),
    (lost_words, "A word is missing: the one that did not fit any more. It is the first word of the next line."),
    *[(lambda t, w, k=k: lines(t, k), "Your lines have the same length whatever `width` says.") for k in (10, 16)],
], look=look, done="Right: every line is as full as it can be, and no word is torn apart. Your terminal, your phone and this page break their lines in the same way.")
