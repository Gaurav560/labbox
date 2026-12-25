"""Checks d02: balanced(text), brackets and a stack."""
from common import Case, check

PARTNER = {")": "(", "]": "[", "}": "{"}


def walk(text, only="()[]{}", lonely=False, crossed=False, left=None, push_all=False):
    """balanced, with a slip: what it says to a closing bracket with nothing open, to one of another kind, and to what is left open at the end."""
    stack = []
    for ch in text:
        if ch in PARTNER and ch in only:
            if not stack and lonely:
                continue
            if not stack or stack.pop() != PARTNER[ch] and not crossed:
                return False
        elif push_all or ch in "([{" and ch in only:
            stack.append(ch)
    return not stack if left is None else left


def each_kind_alone(text):
    return all(walk(text, only=pair) for pair in ("()", "[]", "{}"))


def once(text):
    text = "".join(c for c in text if c in "()[]{}")
    for pair in ("()", "[]", "{}"):
        text = text.replace(pair, "")
    return text == ""


def mirror(text):
    text = [c for c in text if c in "()[]{}"]
    half = len(text) // 2
    return len(text) % 2 == 0 and all(PARTNER.get(b) == a for a, b in zip(text[:half], reversed(text[half:])))


def leftover(text, partner=PARTNER, first=False):
    """What lies on the stack at the end. first: the first closing bracket decides about everything."""
    stack = []
    for ch in text:
        if ch in "([{":
            stack.append(ch)
        elif ch in PARTNER:
            fits = bool(stack) and stack.pop() == partner[ch]
            if first or not fits:
                return fits
    return stack


def wrong_way(text):
    """The dictionary has the opening brackets as its keys."""
    return leftover(text, {opening: closing for closing, opening in PARTNER.items()}) == []


NOTHING_OPEN = "Nothing is open when this closing bracket comes, so it has no partner."
check("balanced", "d02-balanced/brackets.py", "balanced", [
    Case("{a: [1, (2)]}", want=True, tip="Every bracket finds its partner here, and the other characters are ignored."),
    Case("([)]", want=False, tip="The ) comes while [ is still open: the bracket that was opened last has to be closed first."),
    Case("(((", want=False, tip="Three brackets are still open at the end."),
    Case("}", want=False, tip=NOTHING_OPEN),
    Case("", want=True, tip="In an empty text nothing is open, so nothing is missing."),
    Case("f(x[0]) {}", want=True, tip="Every bracket finds its partner, one pair after the other."),
    Case("port = 8000", want=True, tip="There is no bracket in it, so nothing is open: that is balanced."),
    Case("{ port: 8000", want=False, tip="The { is still open at the end."),
    Case("(]", want=False, tip="A ] cannot close a (. Each kind has its own partner."),
    Case("f(1))", want=False, tip="The last ) has nothing left to close."),
    Case(")(", want=False, tip=NOTHING_OPEN),
    Case("{[()()][]}", want=True, tip="Pairs can stand side by side and inside each other."),
    Case("[a] (b", want=False, tip="The ( is still open at the end."),
], slips=[
    (lambda t: all(t.count(a) == t.count(b) for a, b in ("()", "[]", "{}")),
     "Counting is not enough, the order matters as well: a bracket can only close the one that was opened last."),
    (lambda t: walk(t, left=True), "What is still open at the end is not noticed. After the loop, nothing may be left on the stack."),
    (lambda t: walk(t, lonely=True), "A closing bracket with nothing open before it is skipped. It has no partner, so the text is not balanced."),
    (lambda t: walk(t, only="()"), "Your code looks at round brackets only. [ ] and { } count as well."),
    (each_kind_alone, "Each kind of bracket is right on its own, but here they cross. It matters which bracket was opened last, whatever its kind."),
    (lambda t: walk(t, crossed=True), "Your code takes any closing bracket. It has to be the partner of the one that was opened last."),
    (lambda t: walk(t, push_all=True), "Other characters lie on the stack as well. Only an opening bracket belongs there: everything else is skipped."),
    (lambda t: any(c in "()[]{}" for c in t) and walk(t), "A text without brackets has nothing open, so it is balanced."),
    (lambda t: leftover(t, first=True) in (True, []), "Your function gives its answer at the first closing bracket. It is certain only after the last character."),
    (wrong_way, "The opening brackets are the keys of your dictionary. A closing one looks for its partner here, so the closing ones have to be the keys."),
    (once, "One round of taking out pairs is not enough: when the inner pair is gone, the pair around it stands side by side."),
    (mirror, "That asks whether the text is its own mirror. Pairs can also stand side by side."),
    (leftover, "That is what lies on the stack at the end. The task asks whether nothing is left there: True or False."),
], done="Right: the order counts, and not only the number of brackets. Code editors mark a lonely bracket with the same stack.")
