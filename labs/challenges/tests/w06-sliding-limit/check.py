"""Hidden check for one challenge: not too many OTPs. Here stand a right class, the typical slips and what to try; class_check.py plays it
all with the learner's class and says what went wrong. The time is never a real one: it comes in with every call, so nothing here waits."""
import ast

from class_check import Play, check_class, grows
from common import nodes


class SlidingLimiter:
    def __init__(self, limit, window):
        self.look_at(limit, window)
        self.limit, self.window, self.times = limit, window, {}

    def allow(self, key, now):
        self.times[key] = recent = self.young(self.times.get(key, []), now)
        if len(recent) >= self.limit:
            return self.refuse(recent, now)
        recent.append(now)
        return True

    def look_at(self, limit, window):
        if limit < 1 or window < 1:
            raise ValueError("below 1")

    def young(self, times, now):
        return [t for t in times if now - t < self.window]

    def refuse(self, recent, now):
        return False


# ---------- what people typically get wrong: one slip each, and everything else right ----------

class AnyNumbers(SlidingLimiter):
    def look_at(self, limit, window):
        pass


class AnyWindow(SlidingLimiter):
    def look_at(self, limit, window):
        if limit < 1:
            raise ValueError


class AnyLimit(SlidingLimiter):
    def look_at(self, limit, window):
        if window < 1:
            raise ValueError


class OnlyBothTogether(SlidingLimiter):
    def look_at(self, limit, window):
        if limit < 1 and window < 1:
            raise ValueError


class ZeroIsFine(SlidingLimiter):
    def look_at(self, limit, window):
        if limit < 0 or window < 0:
            raise ValueError


class HalfASecondIsFine(SlidingLimiter):
    def look_at(self, limit, window):
        if limit < 1 or window <= 0:
            raise ValueError


class NoWindowOfOne(SlidingLimiter):
    def look_at(self, limit, window):
        if limit < 1 or window <= 1:
            raise ValueError


class NoLimitOfOne(SlidingLimiter):
    def look_at(self, limit, window):
        if limit <= 1 or window < 1:
            raise ValueError


class NoOne(SlidingLimiter):
    def look_at(self, limit, window):
        if limit <= 1 or window <= 1:
            raise ValueError


class TheEdgeCounts(SlidingLimiter):
    def young(self, times, now):
        return [t for t in times if now - t <= self.window]


class NothingLeaves(SlidingLimiter):
    def young(self, times, now):
        return times


class RefusedCount(SlidingLimiter):
    def refuse(self, recent, now):
        recent.append(now)
        return False


class RefusedClear(SlidingLimiter):
    def refuse(self, recent, now):
        recent.clear()
        return False


class FixedWindows(SlidingLimiter):
    def young(self, times, now):
        return [t for t in times if t // self.window == now // self.window]


class WindowFromTheFirst(SlidingLimiter):
    def young(self, times, now):
        return times if times and now - times[0] < self.window else []


class WindowFromTheFirstTry(WindowFromTheFirst):
    """The same, but the first try after a pause opens the window, and the refused ones are counted in it."""

    def refuse(self, recent, now):
        recent.append(now)
        return False


class OneForAll(SlidingLimiter):
    def allow(self, key, now):
        return super().allow("everybody", now)


class OneMore(SlidingLimiter):
    def look_at(self, limit, window):
        super().look_at(limit, window)
        self.more = 1

    def allow(self, key, now):
        self.times[key] = recent = self.young(self.times.get(key, []), now)
        if len(recent) >= self.limit + self.more:
            return False
        recent.append(now)
        return True


class OneLess(OneMore):
    def look_at(self, limit, window):
        super().look_at(limit, window)
        self.more = -1


class NumbersOfItsOwn(SlidingLimiter):
    def __init__(self, limit, window):
        super().__init__(2, 10)


class Bucket(SlidingLimiter):
    """Places come back bit by bit."""

    def allow(self, key, now):
        places, last = self.times.get(key, (self.limit, now))
        places = min(self.limit, places + (now - last) * self.limit / self.window)
        self.times[key] = places - (places >= 1), now
        return places >= 1


class SinceTheLast(SlidingLimiter):
    def allow(self, key, now):
        if key in self.times and now - self.times[key] < self.window / self.limit:
            return False
        self.times[key] = now
        return True


class OneInAWindow(SlidingLimiter):
    def allow(self, key, now):
        if key in self.times and now - self.times[key] < self.window:
            return False
        self.times[key] = now
        return True


class Opposite(SlidingLimiter):
    def allow(self, key, now):
        return not super().allow(key, now)


class WholeSeconds(SlidingLimiter):
    def allow(self, key, now):
        return super().allow(key, int(now))


class NoTimeZero(SlidingLimiter):
    def allow(self, key, now):
        return super().allow(key, now) if now else False


class SameTimeOnce(SlidingLimiter):
    def young(self, times, now):
        return sorted({t for t in times if now - t < self.window})


class LooksAtTheNewest(SlidingLimiter):
    def young(self, times, now):
        return times if times and now - times[-1] < self.window else []


FROM_THE_FIRST = ("Your window begins with a first request, and when it is over, everything is forgotten at once. Every request looks back from its own time, so the "
                  "old ones leave one by one.")
ONE = "1 is not below 1, so it is fine."
BELOW_1 = "Look at both numbers first, before anything is stored: limit or window below 1 is a ValueError."
SLIPS = [
    (AnyNumbers, BELOW_1),
    (AnyWindow, "limit is looked at, and window is not. Below 1, it is a ValueError as well."),
    (AnyLimit, "window is looked at, and limit is not. Below 1, it is a ValueError as well."),
    (OnlyBothTogether, "One of the two is enough: join the questions with or. With and, both would have to be below 1."),
    (ZeroIsFine, "0 is below 1 as well."),
    (HalfASecondIsFine, "0.5 is below 1 as well."),
    (NoWindowOfOne, ONE), (NoLimitOfOne, ONE), (NoOne, ONE),
    (TheEdgeCounts, "A request that is exactly window seconds old no longer counts. Yours stays in for that moment."),
    (NothingLeaves, "In your limiter, an old request counts for ever. Before you count, throw away every time that is window seconds old or older."),
    (RefusedCount, "A refused request leaves no trace, and yours is remembered with the others. Whoever keeps on asking would never get in again."),
    (RefusedClear, "After a refusal, your limiter forgets the requests that it has allowed. They count until they are too old."),
    (FixedWindows, "Your windows begin at fixed times, and at such an edge the count starts at 0 again. Every request looks back from its own time."),
    (WindowFromTheFirst, FROM_THE_FIRST),
    (WindowFromTheFirstTry, FROM_THE_FIRST),
    (OneForAll, "Your limiter counts the requests of all numbers together. Every key has a count of its own."),
    (OneMore, "Your limiter allows one request too many: when limit of them are in the window, it is full."),
    (OneLess, "Your limiter allows one request too few: exactly limit of them fit into the window."),
    (NumbersOfItsOwn, "Your limiter counts with numbers of its own, whatever limit and window say. Keep the two that come in, and use them."),
    (Bucket, "In your limiter, places come back bit by bit while time goes by. Here a place is free again only when the request that took it is window seconds old."),
    (SinceTheLast, "Your limiter asks how long ago the last request was. Two can come one right after the other: what counts is how many there were in the window."),
    (OneInAWindow, "Your limiter remembers only one time for each key, so it allows one request in a window, whatever limit says."),
    (Opposite, "Your answers are the wrong way round: True means that the request may go through."),
    (WholeSeconds, "The times can have decimals, and int cuts them off: 0.5 and 0.9 are not the same moment."),
    (NoTimeZero, "0 is a time like any other. An if on now itself counts it as nothing."),
    (SameTimeOnce, "Several requests can come at the same time, and every one of them counts. A set keeps equal times only once."),
    (LooksAtTheNewest, "The newest time says nothing about the others. The oldest one is the first to be too old, so begin with that one."),
]

PLAYS = [
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 0)', 's.allow("98", 1)', 's.allow("98", 2)', tip="Two in 10 seconds are allowed, and this is the third."),
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 0)', 's.allow("98", 1)', 's.allow("98", 10)', 's.allow("98", 11)',
         tip="The oldest of the two is exactly 10 seconds old, so it no longer counts."),
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 0)', 's.allow("98", 1)', 's.allow("98", 9.5)', tip="The one from 0 is 9.5 seconds old, so it still counts."),
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 0)', 's.allow("98", 9)', 's.allow("98", 9.5)', 's.allow("98", 10)',
         tip="The one from 9.5 was refused and the one from 0 is too old, so only the one from 9 counts."),
    Play("s = SlidingLimiter(1, 10)", 's.allow("98", 0)', 's.allow("98", 4)', 's.allow("98", 8)', 's.allow("98", 10)',
         tip="Only the one from 0 was allowed, and it is 10 seconds old."),
    Play("s = SlidingLimiter(1, 60)", 's.allow("98", 0)', 's.allow("77", 0)', 's.allow("98", 30)', 's.allow("77", 30)', 's.allow("98", 60)',
         tip="98 and 77 are two numbers, and each one has its own count."),
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 8)', 's.allow("98", 9)', 's.allow("98", 10)', 's.allow("98", 11)',
         tip="In the last 10 seconds there were two, at 8 and at 9."),
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 0)', 's.allow("98", 9)', 's.allow("98", 10)', 's.allow("98", 11)', tip="The ones from 9 and 10 still count."),
    Play("s = SlidingLimiter(3, 5)", 's.allow("98", 2)', 's.allow("98", 2)', 's.allow("98", 2)', 's.allow("98", 2)',
         tip="Three are allowed, also when they come at the same time. This is the fourth."),
    Play("s = SlidingLimiter(3, 5)", 's.allow("98", 0)', 's.allow("98", 0)', 's.allow("98", 0)', 's.allow("98", 1)', 's.allow("98", 2)',
         tip="The three from 0 still count."),
    Play("s = SlidingLimiter(2, 10)", 's.allow("98", 0)', 's.allow("98", 0)', 's.allow("98", 5)', tip="Both are 5 seconds old, so both still count."),
    Play("s = SlidingLimiter(1, 10)", 's.allow("98", 0.5)', 's.allow("98", 10.25)', 's.allow("98", 10.5)', tip="The one from 0.5 is too old from 10.5 on, and not before."),
    Play("s = SlidingLimiter(1, 1)", 's.allow("98", 0)', 's.allow("98", 0.5)', 's.allow("98", 1)', tip="One request in one second is allowed."),
    Play("s = SlidingLimiter(1, 2.5)", 's.allow("98", 0)', 's.allow("98", 2)', 's.allow("98", 2.5)', tip="The window is 2.5 seconds long."),
    Play("s = SlidingLimiter(3, 5)", 's.allow("98", 0)', 's.allow("98", 1)', 's.allow("98", 2)', 's.allow("98", 20)', 's.allow("98", 20)', 's.allow("98", 20)',
         's.allow("98", 21)', tip="All the old ones are gone at 20, and three new ones have come."),
    Play("SlidingLimiter(0, 10)", tip=BELOW_1),
    Play("SlidingLimiter(5, 0)", tip=BELOW_1),
    Play("SlidingLimiter(-1, 10)", tip=BELOW_1),
    Play("SlidingLimiter(3, 0.5)", tip="0.5 is below 1 as well."),
]


def look(cls, line, got, want) -> str:
    """A clock of its own, in the learner's code."""
    clocks = [c for c in nodes(getattr(cls, "allow", None), ast.Call) if getattr(c.func, "attr", getattr(c.func, "id", "")) in (
        "time", "monotonic", "perf_counter", "now", "utcnow", "time_ns")]
    return (f"{ast.unparse(clocks[0])} asks the clock of the computer. The time of the request comes in as now, and it can be any time.") if (
        clocks and ".allow(" in line) else ""


def mixed(rng):
    """Two numbers that ask again and again. All the times are halves and quarters, so that no sum is rounded."""
    now, lines = rng.choice([0, 0, 3, 1000]), [f"s = SlidingLimiter({rng.randint(1, 3)}, {rng.choice([5, 10, 2.5, 60])})"]
    for _ in range(rng.randint(5, 16)):
        now += rng.choice([0, 0, 0.5, 1, 1, 2, 2.5, 4, 5, 7.25, 10])
        lines.append(f's.allow("{rng.choice(["98", "98", "77"])}", {now:g})')
    return lines


def slow(cls) -> str:
    """A remark for a limiter whose work grows with the number of people. It is no mistake: the task does not speak of size."""
    def full(size):
        limiter = cls(2, 60)
        for n in range(size):
            limiter.allow(str(n), 0)
        return limiter

    return ("One thing to know: the more numbers your limiter knows, the longer every request takes, because it goes through what all the others have asked. With one "
            "list for each key, in a dictionary, it looks only at its own.") if grows(full, lambda limiter, n: limiter.allow("98", 1)) else ""


check_class("sliding_limit", "w06-sliding-limit/limiter.py", "SlidingLimiter", SlidingLimiter, PLAYS, slips=SLIPS, look=look, mixed=mixed, also=slow,
            pair=Play("a = SlidingLimiter(1, 10)", "b = SlidingLimiter(1, 10)", 'a.allow("98", 0)', 'b.allow("98", 1)', tip="Every limiter counts for itself."),
            done="Solved. Your window slides along with every request, so there is no edge at which somebody gets twice the limit. When many servers share one "
                 "limit, the same list of times often lies in Redis.")
