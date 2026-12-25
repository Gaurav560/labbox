"""Chapter 13: the corrected pass rates against judgy's, and the bootstrap intervals against a reference bootstrap."""
import json
import os
import subprocess
import sys

import judgy
import numpy as np
import r


J = "/opt/ledgerline/judges/"
ITEMS = {i["id"]: i for i in json.load(open(J + "judge_set.json"))}
TEST = sorted(i for i, x in ITEMS.items() if x["split"] == "test")


def load(name):
    """Labels on test, verdicts on test, verdicts on production, as correct.load gives them, whatever the learner's file does."""
    verdicts = {v["id"]: v["verdict"] for v in map(json.loads, open(f"{J}{name}_judge_on_judge_set.jsonl"))}
    return ([int(ITEMS[i]["human"] == "pass") for i in TEST], [int(verdicts[i] == "pass") for i in TEST],
            [int(v["verdict"] == "pass") for v in map(json.loads, open(f"{J}{name}_judge_on_production.jsonl"))])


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
        return None, r.said(p)
    return json.load(open("corrected.json")), None


def test_rogan_gladen():
    def check():
        import correct
        for (observed, tpr, tnr), want in (((0.7, 0.9, 0.8), 0.714), ((0.75, 0.9, 0.8), 0.786), ((0.1, 0.9, 0.8), 0.0), ((0.98, 0.9, 0.9), 1.0)):
            g = correct.corrected(observed, tpr, tnr)
            if not isinstance(g, (int, float)) or abs(g - want) > 0.001:
                return r.failed("rogan_gladen", f"corrected({observed}, {tpr}, {tnr}): " + (
                    "the formula gives a number outside 0..1 here, and a share cannot be that. Return the nearest end." if want in (0.0, 1.0) else
                    "that is not the Rogan-Gladen estimate of the lesson."), want, g)
        for tpr, tnr in ((0.5, 0.45), (0.5, 0.5)):
            try:
                correct.corrected(0.6, tpr, tnr)
            except ValueError:
                continue
            except ZeroDivisionError:
                return r.failed("rogan_gladen", "corrected() divides by zero when TPR + TNR is exactly 1. Refuse such a judge first, with a ValueError.", "ValueError", "ZeroDivisionError")
            return r.failed("rogan_gladen", f"corrected() should raise ValueError for TPR {tpr} and TNR {tnr}: when they add up to 1 or less, the judge carries no information.")
        got, err = run()
        if got is None:
            return r.failed("rogan_gladen", "correct.py wrote no corrected.json: " + err)
        for name in ("first", "reference"):
            labels, preds, unlabeled = load(name)
            # judgy also draws a bootstrap; with one unseeded draw it sometimes found no usable sample and raised (5 December).
            # Only its point estimate is compared here, which does not depend on the draws.
            np.random.seed(13)
            theta, _, _ = judgy.estimate_success_rate(labels, preds, unlabeled, bootstrap_iterations=200)
            g = got.get(name) or {}
            good, bad = [p for x, p in zip(labels, preds) if x], [p for x, p in zip(labels, preds) if not x]
            for key, want, what in (("observed", sum(unlabeled) / len(unlabeled), "is the share of production verdicts that are pass"),
                                    ("tpr", sum(good) / len(good), "is measured on the labelled answers: the share of the expert's passes that the judge passed"),
                                    ("tnr", 1 - sum(bad) / len(bad), "is measured on the labelled answers: the share of the expert's fails that the judge failed"),
                                    ("corrected", theta, "is what corrected() makes of the other three. judgy gets another number")):
                if not isinstance(g.get(key), (int, float)) or abs(g[key] - want) > 0.0011:
                    return r.failed("rogan_gladen", f"{name}: \"{key}\" {what}.", round(want, 3), g.get(key))
        # 14 made-up labels for a weak judge: TPR and TNR are 4/7 each, and rounding them before the correction gives 0.106 instead of 0.111.
        early = correct.estimate([1] * 7 + [0] * 7, [1] * 4 + [0] * 3 + [0] * 4 + [1] * 3, [1] * 4 + [0] * 5)
        if abs(early["corrected"] - 1 / 9) > 0.002:
            return r.failed("rogan_gladen", "estimate() on 14 made-up labels, with TPR 4/7 and TNR 4/7, and 4 of 9 production answers passed: \"corrected\" is off. "
                            "Calculate with the exact numbers, and round only what you return.", 0.111, early["corrected"])
        f, ref = got["first"], got["reference"]
        long = next((k for k in ("observed", "tpr", "tnr", "corrected") if r.unrounded(f[k]) is not None), None)
        if long:
            return r.failed("rogan_gladen", f"all numbers are right. The task asks for 3 places, and \"{long}\" has more. Round what you return, and nothing before that.", round(f[long], 3), f[long])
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
            want = reference_interval(*load(name))
            g = (got.get(name) or {}).get("interval") or []
            if g and (len(g) != 2 or list(g) != sorted(g)):
                return r.failed("bootstrap_interval", f"{name}: interval() returns a list with two numbers, the lower end first.", want, g)
            if len(g) != 2 or any(abs(a - b) > 0.0025 for a, b in zip(g, want)):  # another seed moves the ends by 0.001 or 0.002
                return r.failed("bootstrap_interval", f"{name}: the interval is off. Each time, draw as many labelled answers as there are, with replacement, "
                                "label and verdict together. Work out TPR and TNR on that sample, and correct the same observed rate with them. The two ends are the "
                                "2.5% and the 97.5% point of all the results.", want, g or "an empty list")
        middling = [1] * 45 + [0] * 45, [1] * 36 + [0] * 9 + [0] * 30 + [1] * 15, [1] * 60 + [0] * 40  # a judge with TPR 0.8 and TNR 0.667: no end at 0 or 1
        few_rounds = [list(correct.interval(*middling, n, 13)) for n in (40, 60, 90)]
        if few_rounds[0] == few_rounds[1] == few_rounds[2]:
            return r.failed("bootstrap_interval", "interval() gives exactly the same ends for 40, 60 and 90 iterations: it does not draw as many samples as `iterations` says.", "three slightly different intervals",
                            few_rounds[0])
        if list(correct.interval(*middling, 60, 13)) != few_rounds[1]:
            return r.failed("bootstrap_interval", "two calls with the same data and the same seed give two different intervals. Give your generator the seed that interval() gets, so that everybody can "
                            "repeat your number.", "the same interval twice", "another one")
        few = [1] * 30 + [0] * 4, [1] * 27 + [0] * 3 + [0, 0, 0, 1], [1] * 17 + [0] * 3  # with four bad answers, some samples have none
        try:
            g = correct.interval(*few, 4000, 13)
        except (ZeroDivisionError, ValueError) as e:
            return r.failed("bootstrap_interval", f"interval() stops with {type(e).__name__} when only 4 of the labelled answers are bad: then some samples hold no bad answer "
                            "at all, or have TPR + TNR of 1 or less. Leave such samples out.", [0.7, 1.0], f"{type(e).__name__}: {e}")
        if any(abs(a - b) > 0.04 for a, b in zip(g, (0.7, 1.0))):
            return r.failed("bootstrap_interval", "with only 4 bad answers among the labelled ones, the interval is off. Some samples cannot be corrected there: leave them "
                            "out, instead of counting them with a number of their own.", [0.7, 1.0], g)
        f, ref = got["first"]["interval"], got["reference"]["interval"]
        if r.unrounded([f, ref]) is not None:
            return r.failed("bootstrap_interval", "the interval is right. The task asks for its two ends with 3 places.", [round(x, 3) for x in ref], ref)
        r.passed("bootstrap_interval", f"The first judge's 95% interval is {f[0]:.0%} to {f[1]:.0%}: it says nothing. The reference judge's is "
                 f"{ref[0]:.1%} to {ref[1]:.1%}. A correction is only as good as the judge behind it.")
    r.task("bootstrap_interval", check)
