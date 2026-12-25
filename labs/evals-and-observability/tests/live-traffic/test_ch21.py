"""Chapter 21: hash-sampled online judging with corrected estimates at three sample sizes, and the review queue."""
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

import r

TPR, TNR = 1.0, 0.956
JUDGES = "/opt/ledgerline/judges/"


def number(i):
    return int(hashlib.sha256(i.encode()).hexdigest()[:8], 16)


def corrected(p):
    return min(1.0, max(0.0, (p + TNR - 1) / (TPR + TNR - 1)))


def wilson(k, n, z=1.96):
    p = k / n
    centre, half = (p + z * z / (2 * n)) / (1 + z * z / n), z / (1 + z * z / n) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [centre - half, centre + half]


def reference(verdicts, percent, passes=("pass",), ends=corrected):
    ids = [i for i in verdicts if number(i) % 100 < percent]
    k, n = sum(verdicts[i] in passes for i in ids), len(ids)
    return {"sampled": n, "raw": round(k / n, 3), "corrected": round(corrected(k / n), 3), "interval": [round(ends(x), 3) for x in wilson(k, n)]}


def close(a, b):
    """Equal up to one in the last place, so that rounding a little earlier or later is fine."""
    if isinstance(b, (list, tuple)):
        return isinstance(a, (list, tuple)) and len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return isinstance(a, (int, float)) and abs(a - b) < 0.0011


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=120)
    return p, (json.load(open(out)) if os.path.exists(out) else None)


def test_online_judge():
    def check():
        import online as mine
        for percent in (20, 5, 100):
            for i in mine.VERDICTS:
                rest, got = number(i) % 100, mine.in_sample(i, percent)
                if bool(got) is not (rest < percent):
                    return r.failed("online_judge", f"in_sample({i!r}, {percent}): the first 8 hex digits of this id's sha256, as a number, leave "
                                    f"the remainder {rest} when you divide by 100. The sample of {percent} percent takes 0 to {percent - 1}.", rest < percent, got)
        for percent in (5, 20, 100):
            want, got = reference(mine.VERDICTS, percent), mine.estimate(percent)
            if not isinstance(got, dict) or any(k not in got for k in want):
                return r.failed("online_judge", f"estimate({percent}) has to return a dict with the keys {', '.join(want)}.", want, got)
            bad = [k for k in want if not close(got[k], want[k])]
            if not bad:
                long = r.unrounded({k: got[k] for k in want})
                if long is not None:
                    return r.failed("online_judge", f"estimate({percent}): the numbers are right. The task asks for 3 places: round each one, and only at the end.", round(long, 3), long)
                continue
            why = {"sampled": "It counts the ids of VERDICTS that in_sample() keeps.",
                   "raw": "It is the share of the sampled answers that the judge passed.",
                   "corrected": "It is corrected() of the raw share.",
                   "interval": "It is Wilson's interval for the passes in the sample, with corrected() applied to both ends."}[bad[0]]
            if bad[0] == "raw" and close(got["raw"], reference(mine.VERDICTS, percent, ("pass", "unknown"))["raw"]):
                why += ' An "unknown" verdict is not a pass.'
            if bad[0] == "interval" and close(got["interval"], reference(mine.VERDICTS, percent, ends=lambda x: x)["interval"]):
                why += " Yours are the ends for the raw share, not corrected yet."
            return r.failed("online_judge", f'estimate({percent}): "{bad[0]}" is off. {why}', want[bad[0]], got[bad[0]])
        p, got = run("online.py", "online.json")
        if got is None:
            return r.failed("online_judge", "your functions are right, but online.py wrote no online.json: " + r.said(p))
        r.passed("online_judge", "A fifth of the week, 206 answers, gives 0.751 (0.686 to 0.807). All 1,000 give 0.752 (0.724 to 0.779). The truth "
                 "is 0.750. The number of judged answers sets the error bar, not their share.")
    r.task("online_judge", check)


def reading_order(mine):
    fails = sorted((i for i in mine.VERDICTS if mine.VERDICTS[i] != "pass"), key=lambda i: (mine.LABELS[i]["topic"] not in mine.RISKY, number(i)))
    return fails[:30] + sorted((i for i in mine.VERDICTS if mine.VERDICTS[i] == "pass"), key=number)[:10]


def why_not(mine, got):
    """None when the queue is right, else what is wrong with it: a sentence, what belongs there, what is there."""
    want = reading_order(mine)
    if list(got) == want:
        return None
    if len(got) != 40 or len(set(got)) != 40 or not set(got) <= set(mine.VERDICTS):
        return "The queue holds the ids of 40 different answers.", want[:3] + ["..."], f"{len(got)} entries, {len(set(got))} different: {list(got)[:3]} ..."
    passed = [i for i in got if mine.VERDICTS[i] == "pass"]
    if len(passed) != 10:
        return "30 of the 40 are answers that the judge did not pass, and 10 are answers that it did pass.", "10 passes", f"{len(passed)} passes"
    if list(got[30:]) != passed:
        return "The answers that the judge passed come at the end of the queue.", "10 passes at the end", [mine.VERDICTS[i] for i in got[30:]]
    if passed != want[30:]:
        return "The ten passes are the first ten in the order of order().", want[30:], passed
    unknown = [i for i in want[:30] if mine.VERDICTS[i] != "fail" and i not in got]
    if unknown:
        return (f'The judge did not pass {unknown[0]}: its verdict is "{mine.VERDICTS[unknown[0]]}", and the topic is risky. So it belongs in the queue.',
                f"{unknown[0]} in the first 30", "not there")
    risky = [mine.LABELS[i]["topic"] in mine.RISKY for i in got[:30]]
    needed = sum(mine.LABELS[i]["topic"] in mine.RISKY for i in want[:30])
    if sum(risky) != needed or risky != sorted(risky, reverse=True):
        return ("The failures in risky topics come before all the others.", f"{needed} risky ones first",
                f"{sum(risky)} risky ones" + ("" if risky == sorted(risky, reverse=True) else ", mixed with the others"))
    return "The groups are right, but inside a group the answers follow order().", want[:5] + ["..."], list(got[:5]) + ["..."]


def test_review_queue():
    def check():
        import review as mine
        got = mine.queue()
        if not isinstance(got, (list, tuple)):
            return r.failed("review_queue", "queue() returns a list of ids.", "a list", type(got).__name__)
        wrong = why_not(mine, got)
        if wrong:
            return r.failed("review_queue", *wrong)
        # a made-up week of 82 answers: 17 failures in risky topics (4 of them "unknown"), 25 other failures, 40 passes
        verdicts, labels = {}, {}
        for n in range(82):
            verdicts[f"m{n:02}"] = "pass" if n >= 42 else "unknown" if n % 7 == 3 and n < 28 else "fail"
            labels[f"m{n:02}"] = {"topic": "10-eway-bill" if n % 9 == 0 or (n < 42 and n % 7 in (3, 5)) else "rate-card", "expert": "pass" if n >= 40 else "fail"}
        here = tempfile.mkdtemp()
        with open(f"{here}/verdicts.jsonl", "w") as f:
            f.writelines(json.dumps({"id": i, "verdict": v, "critique": ""}) + "\n" for i, v in verdicts.items())
        with open(f"{here}/labels.json", "w") as f:
            json.dump(labels, f)
        other = r.again("review.py", {JUDGES + "reference_judge_on_production.jsonl": f"{here}/verdicts.jsonl", JUDGES + "production_labels.json": f"{here}/labels.json"}, VERDICTS=verdicts, LABELS=labels)
        wrong = why_not(other, other.queue())
        if wrong:
            return r.failed("review_queue", "your queue is right for this week, but not for a made-up week of 82 answers in VERDICTS and "
                            "LABELS. " + wrong[0], *wrong[1:])
        p, made = run("review.py", "review.json")
        if made is None:
            return r.failed("review_queue", "queue() is right, but review.py wrote no review.json: " + r.said(p))
        r.passed("review_queue", "26 real failures in the queue against 10 in a random forty, all in topics where a mistake costs money. And one of the ten "
                 "passes was wrong: that is what the calibration sample is for.")
    r.task("review_queue", check)
