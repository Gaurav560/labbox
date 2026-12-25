"""Hidden check for one challenge: a cache that remembers the recent ones. Here stand a right class, the typical slips and what to try;
class_check.py plays it all with the learner's class and says what went wrong."""
from class_check import Play, check_class, grows


class RecentCache:
    def __init__(self, capacity):
        self.look_at(capacity)
        self.capacity = capacity
        self.items = {}  # oldest use first

    def get(self, key):
        if key not in self.items:
            return None
        self.items[key] = self.items.pop(key)
        return self.items[key]

    def put(self, key, value):
        self.items.pop(key, None)
        self.items[key] = value
        self.make_room()

    def __len__(self):
        return len(self.items)

    def look_at(self, capacity):
        if capacity < 1:
            raise ValueError("capacity")

    def make_room(self):
        while len(self.items) > self.capacity:
            del self.items[next(iter(self.items))]


# ---------- what people typically get wrong: one slip each, and everything else right ----------

class AnyCapacity(RecentCache):
    def look_at(self, capacity):
        pass


class CapacityZero(RecentCache):
    def look_at(self, capacity):
        if capacity < 0:
            raise ValueError


class NoCapacityOfOne(RecentCache):
    def look_at(self, capacity):
        if capacity <= 1:
            raise ValueError


class GetIsNoUse(RecentCache):
    def get(self, key):
        return self.items.get(key)


class PutIsNoUse(RecentCache):
    def put(self, key, value):
        self.items[key] = value
        self.make_room()


class FirstInFirstOut(PutIsNoUse):
    def get(self, key):
        return self.items.get(key)


class DropsTheNewest(RecentCache):
    def make_room(self):
        while len(self.items) > self.capacity:
            self.items.popitem()


class DropsTheNewestBefore(RecentCache):
    def put(self, key, value):
        if key not in self.items and len(self.items) >= self.capacity:
            self.items.popitem()
        super().put(key, value)


class DropsForAnOldKey(RecentCache):
    def put(self, key, value):
        if len(self.items) >= self.capacity:
            del self.items[next(iter(self.items))]
        super().put(key, value)


class OneTooMany(RecentCache):
    def make_room(self):
        while len(self.items) > self.capacity + 1:
            del self.items[next(iter(self.items))]


class OneTooFew(RecentCache):
    def make_room(self):
        while len(self.items) >= self.capacity:
            del self.items[next(iter(self.items))]


class NoLimit(RecentCache):
    def make_room(self):
        pass


class ZeroIsNothing(RecentCache):
    def get(self, key):
        return super().get(key) if self.items.get(key) else None


class ZeroIsNoUse(RecentCache):
    def get(self, key):
        return super().get(key) if self.items.get(key) else self.items.get(key)


class MissingIsAnError(RecentCache):
    def get(self, key):
        self.items[key]
        return super().get(key)


class MissingIsStored(RecentCache):
    def get(self, key):
        value = self.items.pop(key, None)
        self.items[key] = value
        return value


class KeepsTheOldValue(RecentCache):
    def put(self, key, value):
        super().put(key, self.items.get(key, value))


class LeastOften(RecentCache):
    def __init__(self, capacity):
        super().__init__(capacity)
        self.uses = {}

    def get(self, key):
        if key in self.items:
            self.uses[key] += 1
        return self.items.get(key)

    def put(self, key, value):
        if key not in self.items and len(self.items) >= self.capacity:
            seldom = min(self.items, key=self.uses.get)
            del self.items[seldom], self.uses[seldom]
        self.items[key] = value
        self.uses[key] = self.uses.get(key, 0) + 1


class ThrowsAllAway(RecentCache):
    def make_room(self):
        if len(self.items) > self.capacity:
            last = self.items.popitem()
            self.items = dict([last])


class ToTheOldEnd(RecentCache):
    def get(self, key):
        if key not in self.items:
            return None
        self.items = {key: self.items.pop(key), **self.items}
        return self.items[key]


def old_places_stay(before: bool, strict: bool):
    """Every use goes into a list, and nobody takes the key's old place out of it. before: it drops first and stores then. strict: with del."""
    class OldPlacesStay(RecentCache):
        def __init__(self, capacity):
            super().__init__(capacity)
            self.order = []

        def get(self, key):
            if key in self.items:
                self.order.append(key)
            return self.items.get(key)

        def put(self, key, value):
            if before and key not in self.items and len(self.items) == self.capacity:
                self.drop()
            self.order.append(key)
            self.items[key] = value
            if not before and len(self.items) > self.capacity:
                self.drop()

        def drop(self):
            old = self.order.pop(0)
            if strict:
                del self.items[old]
            self.items.pop(old, None)
    return OldPlacesStay


class MovesOnlyTheFirst(RecentCache):
    def get(self, key):
        return super().get(key) if key == next(iter(self.items), None) else self.items.get(key)


class TextKeys(RecentCache):
    def put(self, key, value):
        super().put(str(key), value)


class LenIsTheRoom(RecentCache):
    def __len__(self):
        return self.capacity


class LenCountsPuts(RecentCache):
    def __init__(self, capacity):
        super().__init__(capacity)
        self.puts = 0

    def put(self, key, value):
        super().put(key, value)
        self.puts += 1

    def __len__(self):
        return min(self.puts, self.capacity)


TWICE = ("Every use puts the key into your list once more, and its old place stays in there too. So a fresh key goes when its old place comes up. Take the "
         "old one out first.")
SLIPS = [
    (AnyCapacity, "Look at capacity first, before anything is made. Below 1 there is no room for a single entry."),
    (CapacityZero, "0 is below 1 as well."),
    (NoCapacityOfOne, "1 is not below 1, so a cache for a single entry is fine."),
    (FirstInFirstOut, "Your cache drops the key that came in first. The question is which one was used longest ago, and every get and every put is a use."),
    (GetIsNoUse, "get gives the value, and the key stays as old as it was. Asking for a key is a use, so it has to be the newest afterwards."),
    (PutIsNoUse, "A put on a key that is there already is a use too. In a dictionary, a new value leaves the key at its old place."),
    (DropsTheNewest, "Your cache drops the newest entry, and the oldest one stays. popitem() of a dictionary takes the last one: it is the first that has to go."),
    (DropsTheNewestBefore, "Your cache drops the one that was used last, and the oldest one stays. In a dictionary, the oldest stands first."),
    (DropsForAnOldKey, "The key was there already, so this put makes the cache no bigger, and nobody has to go."),
    (OneTooMany, "Your cache keeps one entry more than its capacity."),
    (OneTooFew, "Your cache keeps one entry less than its capacity. Exactly capacity entries still fit."),
    (NoLimit, "Nobody ever has to go in your cache. When there are more entries than capacity, the one used longest ago leaves."),
    (ZeroIsNothing, "0 is a value like any other. An if on the value itself takes 0 for nothing: ask whether the key is there."),
    (ZeroIsNoUse, "0 is a value like any other. An if on the value itself takes 0 for nothing, and then the key does not become the newest. Ask whether the key "
                  "is there."),
    (MissingIsAnError, "A key that is not there is nothing special: get gives None for it. Ask first whether it is in."),
    (MissingIsStored, "Asking for a key that is not there has put an entry into your cache."),
    (KeepsTheOldValue, "The key was there already, and it keeps its old value in your cache. The new one takes its place."),
    (LeastOften, "Your cache drops the key that was used least often. What counts is only when a key was used last, and not how many times."),
    (ThrowsAllAway, "Your cache throws all the old entries away when it is full. Only one has to go."),
    (ToTheOldEnd, "After a get, the key stands at the old end of your order, so it goes next. It belongs at the other end, with the newest."),
    *((old_places_stay(before, strict), TWICE) for before in (False, True) for strict in (False, True)),
    (MovesOnlyTheFirst, "get makes a key fresh only when it is the oldest one. Every key that is asked for has to move."),
    (TextKeys, "7 and \"7\" are two different keys. Keep a key as it comes in, without str(...)."),
    (LenIsTheRoom, "len counts the entries that are there, and not the room for them."),
    (LenCountsPuts, "len counts every put, also one on a key that was there already. Let the entries themselves be counted."),
]

PLAYS = [
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.get("a")', 'c.get("b")', "len(c)", tip="There is room for two, so both are there."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.put("c", 3)', "len(c)", 'c.get("a")', 'c.get("b")', 'c.get("c")',
         tip="Three do not fit, and a was used longest ago: it has to go."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.get("a")', 'c.put("c", 3)', 'c.get("b")', 'c.get("a")', 'c.get("c")',
         tip="a has just been asked for, so b was used longest ago."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.put("a", 9)', 'c.put("c", 3)', 'c.get("a")', 'c.get("b")',
         tip="The second put on a makes it fresh, so b was used longest ago."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.put("b", 5)', 'c.get("a")', 'c.get("b")', "len(c)",
         tip="b was there already, so the cache is as full as before."),
    Play("c = RecentCache(3)", 'c.get("a")', "len(c)", 'c.put("b", 2)', "len(c)", tip="A key that is not there gives None, and asking stores nothing."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.get("x")', 'c.get("a")', 'c.get("b")', tip="Asking for x changes nothing."),
    Play("c = RecentCache(1)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.get("a")', 'c.get("b")', "len(c)", tip="There is room for one entry, the newest."),
    Play("c = RecentCache(1)", 'c.put("a", 1)', 'c.put("a", 2)', "len(c)", 'c.get("a")', tip="It is one key, with a new value."),
    Play("c = RecentCache(2)", 'c.put("a", 0)', 'c.put("b", 2)', 'c.get("a")', 'c.put("c", 3)', 'c.get("a")', 'c.get("b")', tip="0 is a value like any other."),
    Play("RecentCache(0)", tip="0 is below 1."),
    Play("RecentCache(-1)", tip="-1 is below 1."),
    Play("c = RecentCache(3)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.put("c", 3)', 'c.get("b")', 'c.put("d", 4)', 'c.put("e", 5)', 'c.get("b")', 'c.get("c")',
         tip="First a had to go, and then c: b was asked for after them."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.get("a")', 'c.get("a")', 'c.put("b", 2)', 'c.put("c", 3)', 'c.get("a")', 'c.get("b")',
         tip="a was used often, but its last use is longest ago."),
    Play("c = RecentCache(3)", 'c.put("a", 1)', 'c.put("b", 2)', 'c.put("c", 3)', 'c.get("c")', 'c.put("d", 4)', 'c.get("c")', 'c.get("a")',
         tip="c was the newest already, and it still is after the get. a was used longest ago."),
    Play("c = RecentCache(2)", 'c.put("a", 1)', 'c.get("a")', 'c.put("b", 2)', 'c.put("c", 3)', 'c.put("d", 4)', "len(c)", 'c.get("c")', 'c.get("d")',
         tip="The two newest are there, c and d."),
    Play("c = RecentCache(2)", 'c.put(7, "x")', "c.get(7)", 'c.put("7", "y")', "c.get(7)", "len(c)", tip="A key can be a number too, and 7 is not \"7\"."),
]


def look(cls, line, got, want) -> str:
    """What the answer itself shows, or the class."""
    if hasattr(getattr(cls, "__dict__", {}).get("get"), "cache_info"):
        return "@lru_cache remembers what get said the first time, also a None, and never looks into your cache again. Take that line away."
    if ".get(" in line and isinstance(got, tuple) and want in got:
        return "That is the key together with its value. get gives back the value alone."
    if ".get(" in line and want is None and got in (-1, False, ""):
        return "When the key is not there, the answer is None."
    return ""


def mixed(rng):
    """Five keys that are put in and asked for, in a cache for one to four."""
    keys = rng.sample(["a", "b", "c", "d", "e"], 5)
    lines = [f"c = RecentCache({rng.randint(1, 4)})"]
    for n in range(rng.randint(6, 18)):
        key = rng.choice(keys)
        lines.append(rng.choice([f'c.put("{key}", {rng.choice([n + 1, n + 1, 0])})', f'c.get("{key}")', f'c.get("{key}")', "len(c)"]))
    return lines + [f'c.get("{key}")' for key in keys] + ["len(c)"]


def slow(cls) -> str:
    """A remark for a cache whose work grows with the number of its entries. It is no mistake: the task does not speak of size."""
    def full(size):
        cache = cls(size)
        for n in range(size):
            cache.put(n, n)
        return cache

    def step(cache, n):
        cache.get(n)
        cache.put(-n, n)

    return ("One thing to know: with more entries, every get or put of yours takes longer, because somewhere it goes through all of them. With 2 that does "
            "not matter, and with 100,000 it does. A dictionary finds a key in one step, however full it is.") if grows(full, step) else ""


check_class("recent_cache", "w04-recent-cache/cache.py", "RecentCache", RecentCache, PLAYS, does=("put",), asks=("__len__",), slips=SLIPS, look=look, mixed=mixed,
            also=slow, pair=Play("a = RecentCache(2)", "b = RecentCache(2)", 'a.put("x", 1)', 'b.get("x")', "len(b)", tip="Every cache has its own entries."),
            done="Solved. That is a real LRU cache. The same idea stands behind functools.lru_cache in Python, and Redis can do it too when its memory is full.")
