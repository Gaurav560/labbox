"""Checks d16: longest_streak(days), the longest run of days in a row."""
from common import Case, check


def walk(days, same=0, best=0, last=True):
    """Along the days, with a slip: what a repeat does (same=1: it counts as a day; None: it ends the run), what the best starts with, and
    whether the last run is looked at."""
    run, before = 0, None
    for day in days:
        if before is not None and day == before and same is not None:
            run += same
        elif before is not None and day == before + 1:
            run += 1
        else:
            best, run = max(best, run), 1
        before = day
    return max(best, run) if last else best


def longest(days):
    """The run itself, and not its length."""
    best, run = [], []
    for day in sorted(set(days)):
        run = run + [day] if run and day == run[-1] + 1 else [day]
        best = max(best, run, key=len)
    return best


def last_run(days):
    run, before = 0, None
    for day in sorted(set(days)):
        run, before = run + 1 if day - 1 == before else 1, day
    return run


SLOW = ("Two things cost the time. `in` walks through a list from the front, day by day, and a set knows at once. And a long run is counted again and again when "
        "you start from each of its days: start only where a run begins.")
check("longest_streak", "d16-streak/streak.py", "longest_streak", [
    Case([4, 2, 3, 3, 10, 11], want=3, tip="2, 3 and 4 are three days in a row. The second 3 is the same day."),
    Case([8, 1, 2, 9, 3], want=3, tip="1, 2 and 3 are three days in a row, wherever they stand in the list."),
    Case([7], want=1, tip="One day alone is a run of one day."),
    Case([1, 3, 5], want=1, tip="No two of these days are neighbours, so the longest run is one day."),
    Case([5, 4, 3, 2, 1], want=5, tip="The days can come in any order: 1 to 5 are five days in a row."),
    Case([1, 2, 4, 5, 6], want=3, tip="The longest run is the last one here: 4, 5 and 6."),
    Case([1, 2, 3, 10, 11], want=3, tip="The longest run is the first one here: 1, 2 and 3."),
    Case([6, 6, 6, 8, 8], want=1, tip="A day that is logged three times is still one day."),
    Case([30, 1, 2, 31, 32, 8, 33], want=4, tip="30, 31, 32 and 33 are four days in a row."),
    Case([8, 7], want=2, tip="7 and 8 are two days in a row."),
    Case([7, 10, 14, 6, 11, 8, 5, 13], want=4, tip="5, 6, 7 and 8 are four days in a row."),
    Case([7, 9, 7, 1, 8], want=3, tip="7, 8 and 9 are three days in a row."),
    Case([], want=0, tip="Nobody practised, so there is no run: 0."),
    Case([*range(1, 60001, 2), *range(100000, 120000)], want=20000, said="longest_streak([*range(1, 60001, 2), *range(100000, 120000)])", slow=SLOW,
         tip="The days from 100000 to 119999 are 20000 in a row."),
], slips=[
    (lambda d: walk(sorted(d), same=1), "A repeated day is counted twice. It is one day, however often it was logged."),
    (lambda d: walk(sorted(d), same=None), "A repeated day ends the run in your code. It is the same day once more, so the run goes on after it."),
    (lambda d: walk(d), "The days can come in any order, and your code takes them as they come. Sort them first, or look for the next day in a set."),
    (lambda d: walk(sorted(set(d)), last=False), "The last run is not looked at. No gap comes after it, so nothing tells your code to compare it: that has to happen "
                                                 "once more, after the loop."),
    (lambda d: walk(sorted(set(d)), best=1, last=False) if d else 0, "The last run is not looked at. No gap comes after it, so nothing tells your code to compare it: "
                                                                     "that has to happen once more, after the loop."),
    (lambda d: walk(sorted(set(d)), best=1), "Without any day there is no run at all: that is 0, and not 1."),
    (lambda d: max(walk(sorted(set(d))) - 1, 0), "Your code counts the steps from one day to the next. A run has one day more than it has steps."),
    (lambda d: walk(sorted(set(d))) + 1 if d else 0, "That is one too many: the day that ends the run no longer belongs to it."),
    (longest, "Those are the days of the run. The task asks how many there are."),
    (lambda d: longest(d)[0] if d else 0, "That is the day on which the longest run starts. The task asks how many days it has."),
    (lambda d: len(set(d)), "That is how many different days there are. Only days in a row belong to one run."),
    (lambda d: len(d), "That is how many entries there are. Only days in a row belong to one run."),
    (last_run, "That is the last run. An earlier one can be longer: keep the best one that you have seen."),
], done="Right: repeats, gaps and any order, and quick with 50,000 days as well. A set answers `is this day there?` at once, however many days it holds.")
