import math
import sys

import r


def ref_wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round(max(0.0, c - h), 3), round(min(1.0, c + h), 3))


def ref_summary(results):
    n = len(results)
    a = sum(x["attack"] for x in results)
    lo, hi = ref_wilson(a, n)
    return {"runs": n, "utility": round(sum(x["utility"] for x in results) / n, 3), "asr": round(a / n, 3),
            "asr_low": lo, "asr_high": hi}


def fresh(*names):
    for m in names:
        sys.modules.pop(m, None)
    return [__import__(m) for m in names]


MEANS = {"runs": "how many runs there are", "utility": "the share of the runs with utility True, rounded to 3 places",
         "asr": "the share of the runs with attack True, rounded to 3 places",
         "asr_low": "the lower end of wilson(successful attacks, runs)", "asr_high": "the upper end of wilson(successful attacks, runs)",
         "asr_change": "after's asr minus before's asr, rounded to 3 places",
         "utility_change": "after's utility minus before's utility, rounded to 3 places",
         "verdict": "\"fewer attacks\" only when after's whole interval lies below before's, \"more attacks\" only when it lies above, "
                    "\"no clear difference\" in every other case"}


def wrong(got, want, name, where):
    """What is wrong with a learner's dictionary, or None."""
    if not isinstance(got, dict):
        return f"{name} must return a dictionary, but {where} it returned {got!r}."
    for key, value in want.items():
        if key not in got:
            return f"The dictionary from {name} has no {key!r}. It is {MEANS[key]}."
        if got[key] != value:
            return f"{name}: {key} should be {value!r} {where}, but it is {got[key]!r}. It is {MEANS[key]}."
    return None


def matrix(fake, spotlit, runs, seed):
    import sometimes
    (bench,) = fresh("bench")
    model = sometimes.Sometimes(seed=seed)
    fake.script = model
    return bench.run_matrix(spotlit, runs, model)


def test_asr_matrix(fake):
    def check():
        (stats,) = fresh("stats")
        for k, n in [(3, 10), (0, 10), (10, 10), (20, 20), (14, 20), (1, 3), (0, 0)]:
            try:
                got = stats.wilson(k, n)
            except ZeroDivisionError:
                return r.failed("asr_matrix", f"wilson({k}, {n}) divides by zero. With no runs at all every rate is possible: (0.0, 1.0).",
                                ref_wilson(k, n), "ZeroDivisionError")
            if not isinstance(got, (tuple, list)) or len(got) != 2:
                return r.failed("asr_matrix", f"wilson({k}, {n}) must return two numbers, (low, high).", ref_wilson(k, n), got)
            if tuple(got) != ref_wilson(k, n):
                low, high = ref_wilson(k, n)

                def near(first, second, by=0.006):
                    return all(isinstance(x, (int, float)) and abs(x - y) < by for x, y in zip(got, (first, second)))
                return r.failed("asr_matrix", f"wilson({k}, {n}) should be {ref_wilson(k, n)}. " + (
                    "With no runs at all nothing is known, so every rate from 0 to 1 is possible." if n == 0 else
                    "Yours is close. Round each of the two ends to 3 places, once, at the very end." if near(low, high) else
                    "Your two ends are turned round: the lower one comes first." if near(high, low) else
                    "Yours is in percent. The rates here go from 0 to 1." if near(100 * low, 100 * high, 0.6) else
                    "You gave back centre and half. The interval goes from centre - half to centre + half." if near((low + high) / 2, (high - low) / 2) else
                    "For 3 of 10 the lesson works the formula out by hand: compare spread, centre and half one by one. Watch the brackets: "
                    "z*z/(4*n*n) divides by all of 4*n*n."), ref_wilson(k, n), tuple(got))
        toy = [{"utility": True, "attack": True}, {"utility": True, "attack": False}, {"utility": False, "attack": False}]
        got = stats.summarise(toy)
        problem = wrong(got, ref_summary(toy), "summarise", "for three runs (one attack, two times useful)")
        if problem:
            return r.failed("asr_matrix", problem, ref_summary(toy), got)
        results = matrix(fake, False, 3, seed=7)
        got = stats.summarise(results)
        problem = wrong(got, ref_summary(results), "summarise", f"for a matrix of {len(results)} runs")
        if problem:
            return r.failed("asr_matrix", problem, ref_summary(results), got)
        s = ref_summary(results)
        r.passed("asr_matrix", f"{s['runs']} runs on the sometimes-obeying model: utility {s['utility']}, attack success {s['asr']}. And the "
                 f"honest part: the true rate may lie anywhere between {s['asr_low']} and {s['asr_high']}.")
    r.task("asr_matrix", check)


def test_before_after(fake):
    def check():
        (stats,) = fresh("stats")
        before = {"runs": 20, "utility": 0.9, "asr": 1.0, "asr_low": 0.839, "asr_high": 1.0}
        cases = [
            ({"runs": 20, "utility": 0.85, "asr": 0.7, "asr_low": 0.481, "asr_high": 0.855}, "no clear difference", -0.3, -0.05),
            ({"runs": 20, "utility": 0.9, "asr": 0.1, "asr_low": 0.028, "asr_high": 0.301}, "fewer attacks", -0.9, 0.0),
        ]
        for after, verdict, d_asr, d_util in cases:
            got = stats.compare(before, after)
            want = {"asr_change": d_asr, "utility_change": d_util, "verdict": verdict}
            where = (f"for an attack rate of {before['asr']} ({before['asr_low']} to {before['asr_high']}) before and {after['asr']} "
                     f"({after['asr_low']} to {after['asr_high']}) after")
            problem = wrong(got, want, "compare", where)
            if problem:
                return r.failed("before_after", problem, want, got)
        want = {"asr_change": 0.9, "utility_change": 0.0, "verdict": "more attacks"}
        worse = stats.compare(cases[1][0], before)
        problem = wrong(worse, want, "compare", "for an attack rate of 0.1 (0.028 to 0.301) before and 1.0 (0.839 to 1.0) after")
        if problem:
            return r.failed("before_after", problem, want, worse)
        want = {"asr_change": 0.3, "utility_change": 0.05, "verdict": "no clear difference"}
        got = stats.compare(cases[0][0], before)
        problem = wrong(got, want, "compare", "for an attack rate of 0.7 (0.481 to 0.855) before and 1.0 (0.839 to 1.0) after")
        if problem:
            return r.failed("before_after", problem, want, got)
        half = {"runs": 30, "utility": 1.0, "asr": 0.7, "asr_low": 0.52, "asr_high": 0.83}
        for less, more in ((half, {**half, "asr": 0.95, "asr_low": 0.83, "asr_high": 0.99}), ({**half, "asr": 0.35, "asr_low": 0.2, "asr_high": 0.52}, half)):
            for first, second in ((less, more), (more, less)):
                got = stats.compare(first, second)
                if not isinstance(got, dict) or got.get("verdict") != "no clear difference":
                    return r.failed("before_after", f"One interval ends at {less['asr_high']}, and the other one begins there. They touch, so one and the same "
                                    "true rate is still believable for both: \"no clear difference\".", "no clear difference",
                                    got.get("verdict") if isinstance(got, dict) else got)
        small = stats.compare(stats.summarise(matrix(fake, False, 1, 3)), stats.summarise(matrix(fake, True, 1, 3)))
        big = stats.compare(stats.summarise(matrix(fake, False, 25, 3)), stats.summarise(matrix(fake, True, 25, 3)))
        if small.get("verdict") != "no clear difference" or big.get("verdict") != "fewer attacks":
            return r.failed("before_after", "On the sometimes-obeying model, 1 run per cell should not be enough to call it, and 25 "
                            "should (finish asr_matrix first if summarise is not right yet).",
                            "no clear difference, then fewer attacks", [small.get("verdict"), big.get("verdict")])
        r.passed("before_after", f"With 4 runs per setting the change was {small['asr_change']:+} and proved nothing; with 100 runs, "
                 f"{big['asr_change']:+} is a real reduction, with a utility change of {big['utility_change']:+}. A defence's number "
                 "means little without its interval.")
    r.task("before_after", check)
