"""Chapter 14: the learner's interval, cluster and pair functions on the lesson's small examples, then intervals.json and
paired.json against the reference statistics on the same recorded conversations."""
import json
import os
import subprocess
import sys

import r
import reference14 as ref


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=120)
    return (json.load(open(out)), None) if os.path.exists(out) else (None, r.said(p))


def near(got, want, by: float) -> bool:
    """Equal up to the last rounded place, so that rounding a little earlier or later never decides."""
    if isinstance(want, list):
        return isinstance(got, (list, tuple)) and len(got) == len(want) and all(near(g, w, by) for g, w in zip(got, want))
    return isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - want) <= by


HINTS = {"n": "how many conversations were graded", "passed": "how many of them no code check flags", "rate": "the share of conversations that pass every code check",
         "wilson": "the Wilson score interval, with z = 1.96", "beta": "the 2.5% and 97.5% points of the Beta distribution with 1 + passes and 1 + fails",
         "se_naive": "the textbook standard error, the square root of p(1 - p) / n",
         "se_clustered": "Miller's formula, with the category of each conversation as its group"}
PLACES = {"n": 0, "passed": 0, "rate": 0.0011, "wilson": 0.0011, "beta": 0.0011, "se_naive": 0.00011, "se_clustered": 0.00011}


def test_wilson_intervals():
    def check():
        import intervals
        for name, fn, made_of in (("wilson", ref.wilson, "Its centre and its half width are both divided by 1 + z² / n, with z = 1.96. Look at the brackets."),
                                  ("beta", ref.beta, "The curve's two numbers are 1 + k and 1 + n - k, and the ends are its 2.5% and its 97.5% point.")):
            for k, n in ((3, 3), (19, 20), (0, 12)):
                g, want = getattr(intervals, name)(k, n), fn(k, n)
                if not near(g, want, 0.0011):
                    return r.failed("wilson_intervals", f"{name}({k}, {n}), the interval for {k} passes out of {n}, is off. {made_of}", want, g)
        g = intervals.clustered_se([True, True, True, False, False, True], ["A", "A", "A", "B", "B", "B"])
        if not near(g, 0.2357, 0.001):
            return r.failed("wilson_intervals", "clustered_se is off for the lesson's six conversations in two groups. For each group, add up x - p over its members first, "
                            "and square that sum. Then add the squares of the groups, take the root and divide by n.", 0.2357, g)
        got, err = run("intervals.py", "intervals.json")
        if got is None:
            return r.failed("wilson_intervals", "intervals.py wrote no intervals.json: " + err)
        for v in ("v1", "v2"):
            want, g = ref.summary(v), got.get(v) or {}
            for k, val in want.items():
                if not near(g.get(k), val, PLACES[k]):
                    return r.failed("wilson_intervals", f"{v}: {k} is off. It is {HINTS[k]}.", val, g.get(k))
        a = ref.summary("v1")
        r.passed("wilson_intervals", f"v1 passes {a['rate']:.1%} (95%: {a['wilson'][0]:.1%} to {a['wilson'][1]:.1%}). Counted per category, "
                 f"the standard error is {a['se_clustered'] / a['se_naive']:.1f} times the naive one: failures come in groups.")
    r.task("wilson_intervals", check)


WHAT = {"n": "how many conversations both versions have", "only_v1": "how many conversations v1 passes and v2 fails", "only_v2": "how many conversations v2 passes and v1 fails",
        "difference": "v2's rate minus v1's", "se_paired": "the standard deviation of the differences (v2 minus v1, per conversation) over the root of n",
        "mcnemar_p": "the p-value of the exact test on the conversations where the two differ", "items_for_3_points": "the power formula with d = 0.03 and the variance of the differences, rounded up"}


def test_paired_comparison():
    def check():
        import paired
        ten = {f"x{i}": (i not in (5, 6, 7, 9), "rate") for i in range(10)}, {f"x{i}": (i not in (8, 9), "rate") for i in range(10)}
        for a, b, where in ((*ten, "on the lesson's ten conversations"), ({**ten[0], "gone": (True, "rate")}, {**ten[1], "new": (False, "rate")}, "when each version also has a conversation that the other lacks"),
                            (ref.results("v1"), ref.results("v2"), "")):
            want = ref.compare(a, b)
            if where:
                try:
                    got = paired.compare(a, b)
                except KeyError as e:
                    return r.failed("paired_comparison", f"compare(a, b) stops with KeyError: {e} {where}. Compare only the conversations that are in both.")
            else:
                got, err = run("paired.py", "paired.json")
                if got is None:
                    return r.failed("paired_comparison", "paired.py wrote no paired.json: " + err)
            if not isinstance(got, dict) or not got:
                return r.failed("paired_comparison", "compare(a, b) returns nothing yet: it should return the seven numbers of the lesson's table.")
            by = {"n": 0, "only_v1": 0, "only_v2": 0, "difference": 0.0011, "se_paired": 0.00011 if not where else 0.011, "mcnemar_p": want["mcnemar_p"] * 0.02,
                  "items_for_3_points": max(5, want["items_for_3_points"] * 0.12) if where else 5}  # dividing by n - 1 instead of n is fine too
            for k, val in want.items():
                if not near(got.get(k), val, by[k]):
                    return r.failed("paired_comparison", f"{k} is off{' ' + where if where else ''}. It is {WHAT[k]}.", val, got.get(k))
        r.passed("paired_comparison", f"On the same 300 conversations v2 fixed {want['only_v2']} and broke {want['only_v1']}: "
                 f"+{want['difference']:.1%} (paired SE {want['se_paired']:.3f}, McNemar p = {want['mcnemar_p']:.2g}). A 3-point "
                 f"difference would need about {want['items_for_3_points']} conversations to see.")
    r.task("paired_comparison", check)
