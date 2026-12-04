"""Chapter 14: intervals.json and paired.json against the reference statistics on the same recorded conversations."""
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
    return (json.load(open(out)), None) if os.path.exists(out) else (None, ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])


HINTS = {"rate": "the share of conversations that pass every code check", "wilson": "the Wilson score interval, z = 1.96",
         "beta": "the 2.5% and 97.5% points of Beta(1 + k, 1 + n - k)", "se_naive": "sqrt(p(1 - p) / n)",
         "se_clustered": "per category, square the sum of (x - p), add those up, take the square root, divide by n",
         "n": "every recorded conversation", "passed": "conversations no code check flags"}


def test_wilson_intervals():
    def check():
        got, err = run("intervals.py", "intervals.json")
        if got is None:
            return r.failed("wilson_intervals", "intervals.py wrote no intervals.json: " + err)
        for v in ("v1", "v2"):
            want = ref.summary(v)
            g = got.get(v) or {}
            for k, val in want.items():
                if g.get(k) != val:
                    return r.failed("wilson_intervals", f"{v}: {k} is off: {HINTS[k]}.", val, g.get(k))
        a = ref.summary("v1")
        r.passed("wilson_intervals", f"v1 passes {a['rate']:.1%} (95%: {a['wilson'][0]:.1%} to {a['wilson'][1]:.1%}). Counted per category, "
                 f"the standard error is {a['se_clustered'] / a['se_naive']:.1f} times the naive one: conversations of one kind fail together.")
    r.task("wilson_intervals", check)


def test_paired_comparison():
    def check():
        got, err = run("paired.py", "paired.json")
        if got is None:
            return r.failed("paired_comparison", "paired.py wrote no paired.json: " + err)
        want = ref.compare(ref.results("v1"), ref.results("v2"))
        for k, val in want.items():
            if got.get(k) != val:
                return r.failed("paired_comparison", f"{k} is off; it comes from the per-conversation differences (v2 minus v1).", val, got.get(k))
        r.passed("paired_comparison", f"On the same 300 conversations v2 fixed {want['only_v2']} and broke {want['only_v1']}: "
                 f"+{want['difference']:.1%} (paired SE {want['se_paired']:.3f}, McNemar p = {want['mcnemar_p']:.2g}). A 3-point "
                 f"difference would need about {want['items_for_3_points']} conversations to see.")
    r.task("paired_comparison", check)
