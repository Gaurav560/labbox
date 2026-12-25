"""Checks d17: flatten(items), boxes inside boxes."""
from common import Case, check, show


def flat(items, deep=99, drop=lambda x: False, keep_empty=False, texts=0):
    """flatten, with a slip: how many levels are opened, what gets lost, whether an empty box stays, and texts=2: every text of two or more
    letters is opened as well."""
    out = []
    for x in items:
        if drop(x):
            continue
        if isinstance(x, list) and deep and (x or not keep_empty) or texts and isinstance(x, str) and len(x) >= texts:
            out += flat(x, deep - 1, drop, keep_empty, texts)
        else:
            out.append(x)
    return out


def for_ever(items):
    """Opens a text again and again: "A" has the letter "A" in it."""
    if any(isinstance(x, str) for x in flat(items)):
        raise RecursionError
    return flat(items)


def boxes(n):
    items = ["A1"]
    for _ in range(n):
        items = [items]
    return items


def first_only(items):
    for x in items:
        return first_only(x) if isinstance(x, list) else [x]
    return []


def look(fn, args, got, want):
    if not isinstance(got, list):
        return ""
    box = next((x for x in got if isinstance(x, list)), None)
    if box is not None:
        return f"There is still a box in your answer: {show(box, 80)}."
    if len(got) != len(want):
        return f"There are {len(want)} items in the boxes, and your answer has {len(got)}."
    return "The right items, in another order. They keep the order in which they stand there." if sorted(map(repr, got)) == sorted(map(repr, want)) else ""


check("flatten", "d17-flatten/flatten.py", "flatten", [
    Case(["A", ["B", ["C"]], []], want=["A", "B", "C"]),
    Case(["AB", ["CD"]], want=["AB", "CD"], tip="A text is an item, and it stays in one piece."),
    Case([["K7", "K8"], "K9"], want=["K7", "K8", "K9"]),
    Case([1, [2, 3], [4, [5, [6]]]], want=[1, 2, 3, 4, 5, 6]),
    Case([[[["K7"], "K8"]], "K9"], want=["K7", "K8", "K9"], tip="The items keep the order in which they stand there, whatever box they lie in."),
    Case(["A1", ["A1", ["B2", "A1"]]], want=["A1", "A1", "B2", "A1"], tip="The same code can be there several times, and every one of them counts."),
    Case([3, [0, [0, 1]]], want=[3, 0, 0, 1], tip="0 is an item like any other."),
    Case(["AB", ["CD", 0]], want=["AB", "CD", 0], tip="A text stays in one piece, and 0 is an item like any other."),
    Case([[], [[]]], want=[], tip="There are only empty boxes in it, so there is no item."),
    Case([[], [[]], [[], []]], want=[], tip="There are only empty boxes in it, so there is no item."),
    Case([], want=[], tip="An empty list has no items."),
    Case(boxes(60), want=["A1"], said='flatten([[[ ... ["A1"] ... ]]])', tip="There are 60 boxes, one inside the other, and A1 lies in the last one. Your code has to "
                                                                            "open boxes until there are none left."),
], slips=[
    (lambda i: i, "That is the list just as it came in, with all its boxes. When you open one, its items go into the answer one by one: `append` puts a whole list in as one "
                  "item, and `extend` puts in what lies in the list."),
    *[(lambda i, n=n: flat(i, deep=n), f"Your code opens {'only one level' if n == 1 else f'{n} levels and no more'}. Boxes can lie inside each other as deep as they like.")
      for n in range(1, 11)],
    (for_ever, 'A text is a row of texts itself: "A" has the letter "A" in it, and so on without an end. Only real lists are opened.'),
    (lambda i: flat(i, texts=2), "Your code opens the texts as well, letter by letter. Only real lists are opened."),
    (lambda i: [x for entry in i for x in entry], "Your code opens the first level only, and everything on it, a text as well, letter by letter. Only real lists are "
                                                  "opened, as deep as they go."),
    (lambda i: [x for x in i if not isinstance(x, list)], "The items of the inner boxes are missing. When the function calls itself, it gets an answer back, and your code "
                                                          "has to do something with it."),
    (lambda i: flat(i)[::-1], "The right items, from the back to the front. Turn the answer round at the end, or take the items from the other side."),
    (lambda i: flat(i, drop=lambda x: not x), "0 and an empty text get lost: Python counts them as false. Ask only whether an entry is a list."),
    (lambda i: flat(i, keep_empty=True), "An empty box stays in the answer. It has no items, so nothing of it is left."),
    (lambda i: list(dict.fromkeys(flat(i))), "Items that come twice are there only once. Every one of them has to be packed."),
    (first_only, "Only the first entry is there. A `return` inside the loop ends the work after one entry."),
    (lambda i: [str(x) for x in flat(i)], "The numbers have become texts. Give back the items just as they are."),
], look=look, keep="the list that came in is another one afterwards, and Vikram still needs his shipment record. Only read from it.",
      done="Right, down to the last box and in the right order. Folders on a disk, comments under comments and web pages are nested in the same way.")
