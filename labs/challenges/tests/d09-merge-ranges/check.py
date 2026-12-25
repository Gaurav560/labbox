"""Checks d09: merge(slots), overlapping and touching slots put together."""
from itertools import pairwise

from common import Case, check


def walk(slots, order=sorted, gap=0, end=max, start=lambda a, b: a):
    """merge, with a slip: no order, a gap that is swallowed (or -1: touching ones stay apart), another end or start for the merged slot."""
    out = []
    for a, b in order(slots):
        if out and a <= out[-1][1] + gap:
            out[-1] = (start(out[-1][0], a), end(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def two_by_two(slots):
    slots, out = sorted(slots), []
    while slots:
        slot = slots.pop(0)
        if slots and slots[0][0] <= slot[1]:
            slot = (slot[0], max(slot[1], slots.pop(0)[1]))
        out.append(slot)
    return out


def merged_only(slots):
    slots = sorted(slots)
    return [(a, max(b, d)) for (a, b), (c, d) in zip(slots, slots[1:]) if c <= b]


def look(fn, args, got, want):
    try:
        if sorted(got) == want:
            return "The right slots, but not sorted by their start."
        for a, b in pairwise(sorted(got)):
            if b[0] <= a[1]:
                return f"{a} and {b} overlap or touch, so they belong together."
    except (TypeError, IndexError):
        pass
    return ""


check("merge", "d09-merge-ranges/hours.py", "merge", [
    Case([(9, 11), (10, 12), (14, 15)], want=[(9, 12), (14, 15)]),
    Case([(1, 3), (3, 5)], want=[(1, 5)], tip="They touch at 3, so the microscope is busy from 1 to 5 without a gap."),
    Case([(3, 5), (1, 3)], want=[(1, 5)], tip="They touch at 3, whichever of them comes first in the list."),
    Case([(5, 6), (1, 2)], want=[(1, 2), (5, 6)], tip="The answer is sorted by start, whatever order the slots came in."),
    Case([(8, 18), (9, 10)], want=[(8, 18)], tip="The short slot lies inside the long one, so that one stays as it is."),
    Case([(1, 10), (2, 3), (4, 5)], want=[(1, 10)], tip="Both short slots lie inside the long one, so it stays as it is."),
    Case([(9, 11), (12, 13)], want=[(9, 11), (12, 13)], tip="From 11 to 12 the microscope is free, so these two stay apart."),
    Case([(7, 9), (1, 4), (5, 8), (2, 6)], want=[(1, 9)], tip="Each of them overlaps with the next one, so all four become one."),
    Case([(14, 15), (8, 9), (10, 12), (11, 13)], want=[(8, 9), (10, 13), (14, 15)]),
    Case([(9, 12), (9, 10), (9, 12)], want=[(9, 12)], tip="All three start at 9, and the longest one covers the others."),
    Case([(1, 2), (9, 17), (10, 12)], want=[(1, 2), (9, 17)], tip="The short slot lies inside the long one, so the end stays 17."),
    Case([(15, 19)], want=[(15, 19)], tip="One slot alone stays as it is."),
    Case([], want=[], tip="Nobody booked anything, so there is no busy time: an empty list."),
], slips=[
    (lambda s: s, "Those are the slots just as they came in."),
    (lambda s: walk(s, order=list), "The slots can come in any order, and your code takes them as they come. Sort them by their start first."),
    (lambda s: walk(s, gap=-1), "Two slots that only touch belong together as well: the next one may start exactly where this one ends."),
    (lambda s: walk(s, end=lambda a, b: b), "Your code takes the end of the second slot, even when that comes earlier. A slot inside another one must not make it "
                                            "shorter."),
    (lambda s: walk(s)[:-1], "The last slot is missing. Nothing comes after it, so it has to be added once more, after the loop."),
    (lambda s: walk(s, order=lambda x: sorted(x, key=lambda slot: slot[1]), start=min), "Your code sorts by the end of the slots. The start is what counts."),
    (lambda s: [(min(a for a, _ in s), max(b for _, b in s))] if s else [], "That is one slot from the first start to the last end. Where nobody booked, the "
                                                                            "microscope is free."),
    (two_by_two, "Two slots at a time are put together, and a third one is not. Compare each slot with the one that was merged last."),
    (lambda s: walk(s, gap=1), "An hour that nobody booked is gone: a slot has to start before the last one ends, or exactly then."),
    (merged_only, "Slots that meet no other one are missing. They belong in the answer as they are."),
    (lambda s: walk(s, start=lambda a, b: b), "The merged slot starts where the second one started. It has to start where the first one did."),
], look=look, done="Right: sorted once, walked once, and a slot inside another does no harm. Calendars find your free hours in the same way.")
