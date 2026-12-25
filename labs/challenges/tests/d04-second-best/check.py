"""Checks d04: runner_up(scores), the second largest distinct score."""
from common import Case, called, check


def two(scores, start=None, between=True):
    """The two best on one walk, with a slip: a fixed start, or no eye for a score between the two."""
    first = second = start
    for s in scores:
        if first is None or s > first:
            first, second = s, first
        elif between and s < first and (second is None or s > second):
            second = s
    return second


def enough(fn):
    return lambda scores: fn(scores) if len(set(scores)) > 1 else None


def look(fn, args, got, want):
    if called(fn, "set") and not any(called(fn, tool) for tool in ("sorted", "sort", "max", "nlargest")):
        return "A set drops the repeats, and it has no order: the last thing in it is not the largest."
    if want is None and got in (0, -1, -2):
        return f"When there is no runner-up, the answer is None. {got} could be a real score."
    return ""


FROM_ZERO = "Here every score is below 0. A search that starts at 0 finds nothing above it: start without a number."
NO_ONE = "There are fewer than two distinct scores, so there is no runner-up: the answer is None."
check("runner_up", "d04-second-best/scores.py", "runner_up", [
    Case([70, 90, 90], want=70, tip="The two 90s are one score, and the next one below is 70."),
    Case([85, 92, 78], want=85),
    Case([1, 9, 3, 9, 7], want=7),
    Case([90, 70, 80], want=80, tip="80 comes last in the list, and is still the second best."),
    Case([85, 60, 92, 78, 92, 85, 60], want=85),
    Case([5], want=None, tip=NO_ONE),
    Case([], want=None, tip=NO_ONE),
    Case([4, 4, 4], want=None, tip=NO_ONE),
    Case([40, 40], want=None, tip=NO_ONE),
    Case([-2, -5], want=-5, tip="Scores can be negative: -5 is the second best here."),
    Case([-5, -2, -9], want=-5, tip="Scores can be negative: -5 is the second best here."),
    Case([0, 10], want=0, tip="0 is a real score."),
    Case([-3, 0, -3], want=-3),
], slips=[
    (lambda s: sorted(s)[-2] if len(s) > 1 else None, "The best score is there twice, and your code counts it twice. A score that repeats is still one score."),
    (lambda s: sorted(s)[-2], "The best score is there twice, and your code counts it twice. A score that repeats is still one score."),
    (enough(lambda s: sorted(set(s))[1]), "That is the second smallest score. The runner-up stands next to the largest."),
    (enough(lambda s: max(s)), "That is the best score. The runner-up comes right after it."),
    (enough(lambda s: s.index(sorted(set(s))[-2])), "That is where the runner-up stands in the list. Give back the score itself."),
    (lambda s: two(s, between=False), "Your code misses a score that comes after the best one and lies between the two."),
    (lambda s: two(s, start=0), FROM_ZERO),
    (lambda s: two(s, start=0) or None, FROM_ZERO),
    (enough(lambda s: two(s, start=0)), FROM_ZERO),
    (lambda s: two(s) or None, "0 is a real score, but Python counts it as false, like None. Ask whether it `is None`, or how many scores there are."),
], look=look, done="Right: ties count once, 0 and negative scores are scores too, and nobody is made runner-up who is not there.")
