"""Chapter 13: the corrected pass rates against judgy's, and the bootstrap intervals against a reference bootstrap."""
import json
import os
import subprocess
import sys

import judgy
import numpy as np
import r


def reference_interval(labels, preds, unlabeled):
    rng = np.random.default_rng(13)
    labels, preds = np.asarray(labels), np.asarray(preds)
    observed, n, out = sum(unlabeled) / len(unlabeled), len(labels), []
    for _ in range(20000):
        pick = rng.integers(0, n, n)
        lab, pre = labels[pick], preds[pick]
        if lab.sum() in (0, n):
            continue
        tpr = (pre[lab == 1]).mean()
        tnr = (1 - pre[lab == 0]).mean()
        if tpr + tnr <= 1:
            continue
        out.append(min(1, max(0, (observed + tnr - 1) / (tpr + tnr - 1))))
    return [round(float(np.percentile(out, 2.5)), 3), round(float(np.percentile(out, 97.5)), 3)]


def run():
    if os.path.exists("corrected.json"):
        os.remove("corrected.json")
    p = subprocess.run([sys.executable, "correct.py"], capture_output=True, text=True, timeout=180)
    if not os.path.exists("corrected.json"):
        return None, ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200]
    return json.load(open("corrected.json")), None


def test_rogan_gladen():
    def check():
        import correct
        try:
            correct.corrected(0.6, 0.5, 0.45)
            return r.failed("rogan_gladen", "corrected() should raise ValueError when TPR + TNR <= 1: such a judge carries no information.")
        except ValueError:
            pass
        got, err = run()
        if got is None:
            return r.failed("rogan_gladen", "correct.py wrote no corrected.json: " + err)
        for name in ("first", "reference"):
            labels, preds, unlabeled = correct.load(name)
            # judgy also draws a bootstrap; with one unseeded draw it sometimes found no usable sample and raised (5 December).
            # Only its point estimate is compared here, which does not depend on the draws.
            np.random.seed(13)
            theta, _, _ = judgy.estimate_success_rate(labels, preds, unlabeled, bootstrap_iterations=200)
            g = got.get(name) or {}
            if round(sum(unlabeled) / len(unlabeled), 3) != g.get("observed"):
                return r.failed("rogan_gladen", f"{name}: \"observed\" is the share of production verdicts that are pass.", round(sum(unlabeled) / len(unlabeled), 3), g.get("observed"))
            if g.get("corrected") != round(theta, 3):
                return r.failed("rogan_gladen", f"{name}: the corrected rate differs from judgy's: (observed + TNR - 1) / (TPR + TNR - 1), "
                                "with TPR and TNR from the labelled test answers.", round(theta, 3), g.get("corrected"))
        f, ref = got["first"], got["reference"]
        r.passed("rogan_gladen", f"The first judge saw {f['observed']:.1%} pass and corrects to {f['corrected']:.1%}; the reference judge saw "
                 f"{ref['observed']:.1%} and corrects to {ref['corrected']:.1%}. Same answers, very different instruments.")
    r.task("rogan_gladen", check)


def test_bootstrap_interval():
    def check():
        import correct
        got, err = run()
        if got is None:
            return r.failed("bootstrap_interval", "correct.py wrote no corrected.json: " + err)
        for name in ("first", "reference"):
            want = reference_interval(*correct.load(name))
            g = (got.get(name) or {}).get("interval") or []
            if len(g) != 2 or any(abs(a - b) > 0.02 for a, b in zip(g, want)):
                return r.failed("bootstrap_interval", f"{name}: the 95% interval should come from resampling the labelled test answers, "
                                "recomputing TPR and TNR, and correcting the same observed rate each time.", want, g)
        f, ref = got["first"]["interval"], got["reference"]["interval"]
        r.passed("bootstrap_interval", f"The first judge's 95% interval is {f[0]:.0%} to {f[1]:.0%}: it says nothing. The reference judge's is "
                 f"{ref[0]:.1%} to {ref[1]:.1%}. A correction is only as good as the judge behind it.")
    r.task("bootstrap_interval", check)
