"""Hidden check for one challenge: the spare parts store. Here stand a right class, the typical slips and what to try; class_check.py
plays it all with the learner's class and says what went wrong."""
import ast

from class_check import Play, check_class
from common import called, nodes


class Store:
    def __init__(self):
        self.parts = {}

    def add(self, part, qty):
        self.above_0(qty)
        self.parts[part] = self.count(part) + qty

    def take(self, part, qty):
        self.above_0(qty)
        if qty > self.count(part):
            raise ValueError("not enough")
        self.parts[part] -= qty

    def count(self, part):
        return self.parts.get(part, 0)

    def reorder(self, minimum):
        return sorted(part for part in self.parts if self.parts[part] < minimum)

    def above_0(self, qty):
        if qty <= 0:
            raise ValueError("above 0")


# ---------- what people typically get wrong: one slip each, and everything else right ----------

class Replaces(Store):
    def add(self, part, qty):
        self.above_0(qty)
        self.parts[part] = qty


class AddsToNothing(Store):
    def add(self, part, qty):
        self.above_0(qty)
        self.parts[part] += qty


class AddsTheWrongOnes(Store):
    def add(self, part, qty):
        if qty > 0:
            raise ValueError


class AddsAnything(Store):
    def add(self, part, qty):
        self.parts[part] = self.count(part) + qty


class AddsNothing(AddsAnything):
    def add(self, part, qty):
        if qty < 0:
            raise ValueError
        super().add(part, qty)


class AddsBeforeItLooks(AddsAnything):
    def add(self, part, qty):
        super().add(part, qty)
        self.above_0(qty)


class KnowsRefusedParts(Store):
    def add(self, part, qty):
        self.parts.setdefault(part, 0)
        super().add(part, qty)


class TakesWithoutLooking(Store):
    def take(self, part, qty):
        self.above_0(qty)
        self.parts[part] = self.count(part) - qty


class TakesWhatIsThere(Store):
    def take(self, part, qty):
        self.above_0(qty)
        self.parts[part] = max(0, self.count(part) - qty)


class TakesBeforeItLooks(TakesWithoutLooking):
    def take(self, part, qty):
        super().take(part, qty)
        if self.count(part) < 0:
            raise ValueError


class LooksForSomethingOnly(TakesWithoutLooking):
    def take(self, part, qty):
        if not self.count(part):
            raise ValueError
        super().take(part, qty)


class RefusesTheLastOnes(Store):
    def take(self, part, qty):
        if qty == self.count(part):
            raise ValueError
        super().take(part, qty)


class NoSuchKey(Store):
    def take(self, part, qty):
        self.above_0(qty)
        self.parts[part]
        super().take(part, qty)


class TakesMinusThree(Store):
    def take(self, part, qty):
        if qty > self.count(part):
            raise ValueError
        self.parts[part] = self.count(part) - qty


class TakesNothing(Store):
    def take(self, part, qty):
        if qty:
            super().take(part, qty)


class ForgetsWhatIsEmpty(Store):
    def take(self, part, qty):
        super().take(part, qty)
        if not self.parts[part]:
            del self.parts[part]


class KnowsTakenParts(Store):
    def take(self, part, qty):
        self.parts.setdefault(part, 0)
        super().take(part, qty)


class LearnsByAsking(Store):
    def count(self, part):
        return self.parts.setdefault(part, 0)


class OrdersTheMinimum(Store):
    def reorder(self, minimum):
        return super().reorder(minimum + 1)


class OrdersUnsorted(Store):
    def reorder(self, minimum):
        return [part for part in self.parts if self.parts[part] < minimum]


class OrdersByNumber(Store):
    def reorder(self, minimum):
        return sorted(OrdersUnsorted.reorder(self, minimum), key=self.count)


class OrdersTheFull(Store):
    def reorder(self, minimum):
        return sorted(part for part in self.parts if self.parts[part] > minimum)


class OrdersOne(Store):
    def reorder(self, minimum):
        return super().reorder(minimum)[:1]


class OrdersAndForgets(Store):
    def reorder(self, minimum):
        low = super().reorder(minimum)
        for part in low:
            del self.parts[part]
        return low


SLIPS = [
    (Replaces, "add puts the new number in the place of the old one. The new parts come on top of what is there already."),
    (AddsToNothing, "The first time a part comes in, the dictionary has no such key yet, so there is nothing to add to."),
    (AddsTheWrongOnes, "10 is above 0, so add takes it. Turn the comparison round."),
    (AddsAnything, "add takes every number. Ask first whether it is above 0."),
    (AddsNothing, "0 is not above 0, so add refuses it as well."),
    (AddsBeforeItLooks, "add changes the number first and looks at qty afterwards. Look first: a refused call leaves the store as it was."),
    (KnowsRefusedParts, "The add was refused, and still the store knows the part now. Look at qty before you touch anything."),
    (TakesWithoutLooking, "take hands out more than there is. Look first whether there are enough, and refuse when there are not."),
    (TakesWhatIsThere, "take hands out what is there and says nothing. It is all or nothing: when there are not enough, nothing leaves the shelf."),
    (TakesBeforeItLooks, "take changes the number first and looks afterwards, so a refused request leaves a wrong number behind. Look first."),
    (LooksForSomethingOnly, "take asks whether there is anything left, and not whether there is enough of it."),
    (RefusesTheLastOnes, "Taking the last ones is fine: then 0 are left. Only more than there are is refused."),
    (NoSuchKey, "The store has never had this part, so the dictionary has no such key. That means there are 0 of it: refuse the call like any other that "
                "asks for too many."),
    (TakesMinusThree, "Taking -3 puts 3 in. take refuses every qty that is not above 0, just like add."),
    (TakesNothing, "0 is not above 0, so take refuses it as well."),
    (ForgetsWhatIsEmpty, "The part that has run out is missing on the list, and it is needed most of all. 0 is below every minimum."),
    (KnowsTakenParts, "The take was refused, and still the store knows the part now. A refused call leaves everything as it was."),
    (LearnsByAsking, "Asking for a part put it into your store. A dictionary that makes missing entries by itself, a defaultdict, does that when you "
                     "read it with square brackets."),
    (OrdersTheMinimum, "Exactly the minimum is still enough. Only parts with fewer than that are on the list."),
    (OrdersUnsorted, "The right names, in the order in which they came into the store. The list goes from A to Z."),
    (OrdersByNumber, "The right names, in the order of their numbers. The list goes from A to Z."),
    (OrdersTheFull, "Those are the parts with more than the minimum. Turn the comparison round."),
    (OrdersOne, "Only the first of them is there. Does a return stand inside your loop? It ends the method on the first lap."),
    (OrdersAndForgets, "reorder only looks. Yours takes the parts out of the store, and the next question about them goes wrong."),
]

PLAYS = [
    Play("s = Store()", 's.add("fuse", 10)', 's.take("fuse", 4)', 's.count("fuse")', tip="10 went in, and 4 were taken."),
    Play("s = Store()", 's.add("fuse", 10)', 's.add("fuse", 5)', 's.count("fuse")', tip="10 went in, and then 5 more."),
    Play("s = Store()", 's.count("wiper")', tip="Of a part that the store has never had, there are 0."),
    Play("s = Store()", 's.add("wiper", 2)', 's.add("belt", 9)', 's.add("pad", 1)', 's.add("fuse", 2)', "s.reorder(3)",
         tip="Of these three, fewer than 3 are left."),
    Play("s = Store()", 's.add("pad", 3)', 's.add("fuse", 2)', "s.reorder(3)", tip="Exactly the minimum is still enough."),
    Play("s = Store()", 's.add("pad", 2)', 's.take("pad", 5)', 's.count("pad")',
         tip="There are only 2. The request is refused, and nothing changes."),
    Play("s = Store()", 's.add("pad", 2)', 's.take("pad", 2)', 's.count("pad")', "s.reorder(1)",
         tip="Nothing is left of it, so it has to be ordered."),
    Play("s = Store()", 's.take("bolt", 1)', "s.reorder(5)", tip="The store has never had a bolt."),
    Play("s = Store()", 's.add("pad", 2)', 's.add("pad", -3)', 's.add("pad", 0)', 's.count("pad")', tip="add refuses every qty that is not above 0."),
    Play("s = Store()", 's.add("pad", 2)', 's.take("pad", -3)', 's.take("pad", 0)', 's.count("pad")',
         tip="take refuses every qty that is not above 0."),
    Play("s = Store()", 's.add("bolt", 0)', "s.reorder(5)", tip="The add was refused, so the store does not know a bolt."),
    Play("s = Store()", 's.add("pad", 2)', 's.count("bolt")', "s.reorder(5)", tip="Asking for a bolt does not put one into the store."),
    Play("s = Store()", 's.add("pad", 2)', "s.reorder(5)", "s.reorder(5)", 's.count("pad")', tip="reorder only looks, and changes nothing."),
    Play("s = Store()", "s.reorder(5)", tip="An empty store has nothing on its list."),
]


def look(cls, line, got, want) -> str:
    """What the answer itself shows, or the code."""
    if line.startswith("s.reorder"):
        if isinstance(got, dict) or isinstance(got, (list, tuple)) and any(isinstance(x, (tuple, list)) for x in got):
            return "The list holds the names alone, without their numbers."
        if isinstance(got, (set, frozenset)):
            return "That is a set, and a set has no order. The task asks for a list, from A to Z."
        if isinstance(got, str):
            return "That is one text. The task asks for a list, with every name as an item of its own."
        take = getattr(cls, "take", None)
        if got == [] and want and (nodes(take, ast.Delete) or called(take, "pop")):
            return "take throws a part away when nothing is left of it, and that part is needed most of all. Keep it, with 0."
    return ""


def mixed(rng):
    """A working day: parts come, parts go, somebody asks."""
    lines = ["s = Store()"]
    for _ in range(14):
        part = rng.choice(["fuse", "pad", "wiper", "belt"])
        lines.append(rng.choice([
            f's.add("{part}", {rng.choice([1, 2, 3, 5, 8, 0, -2])})', f's.add("{part}", {rng.randint(1, 9)})',
            f's.take("{part}", {rng.choice([1, 2, 3, 4, 6, 0, -1])})', f's.take("{part}", {rng.randint(1, 6)})',
            f's.count("{part}")', f"s.reorder({rng.randint(0, 9)})"]))
    return lines + ["s.reorder(4)", *(f's.count("{part}")' for part in ("fuse", "pad", "wiper", "belt"))]


check_class("spare_parts", "w01-spares/store.py", "Store", Store, PLAYS, does=("add", "take"), asks=("count", "reorder"), slips=SLIPS, look=look,
            mixed=mixed,
            pair=Play("a = Store()", "b = Store()", 'a.add("fuse", 10)', 'b.count("fuse")', "b.reorder(20)",
                      tip="Every Store() is a store of its own."),
            done="Solved. With your store, a request happens completely or not at all, so its numbers can always be trusted. That is what a class is "
                 "for: the data, and right beside it the rules that keep it right.")
