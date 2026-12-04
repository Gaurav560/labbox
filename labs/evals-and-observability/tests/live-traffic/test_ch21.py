"""Chapter 21: hash-sampled online judging with corrected estimates at three sample sizes, and the daily review queue."""
import hashlib
import json
import os
import subprocess
import sys

import r


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=120)
    return p, (json.load(open(out)) if os.path.exists(out) else None)


def test_online_judge():
    def check():
        import online as mine
        for i in ("p0001", "p0417", "p0999"):
            want = int(hashlib.sha256(i.encode()).hexdigest()[:8], 16) % 100 < 20
            if mine.in_sample(i, 20) is not want:
                return r.failed("online_judge", f"in_sample({i!r}, 20): the first 8 hex digits of sha256 as a number, modulo 100, "
                                "below the percent.", want, mine.in_sample(i, 20))
        p, got = run("online.py", "online.json")
        want = {"5": {"sampled": 52, "raw": 0.769, "corrected": 0.759, "interval": [0.622, 0.856]},
                "20": {"sampled": 206, "raw": 0.762, "corrected": 0.751, "interval": [0.686, 0.807]},
                "100": {"sampled": 1000, "raw": 0.763, "corrected": 0.752, "interval": [0.724, 0.779]}}
        if got != want:
            key = next((k for k in want if (got or {}).get(k) != want[k]), "20")
            return r.failed("online_judge", f"estimate({key}): k judge passes in the sample, corrected; the interval is Wilson's "
                            "on k of n with both ends corrected, all rounded to 3 places.", want[key], (got or {}).get(key))
        r.passed("online_judge", "A fifth of the week, 206 answers, gives 0.751 (0.686 to 0.807); all 1,000 give 0.752. The truth "
                 "is 0.75. The sample size sets the error bar, not the share.")
    r.task("online_judge", check)


def test_review_queue():
    def check():
        p, got = run("review.py", "review.json")
        if got is None:
            return r.failed("review_queue", "review.py wrote no review.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        q = got["queue"]
        if len(q) != 40 or len(set(q)) != 40:
            return r.failed("review_queue", "The queue holds 40 different answers.", 40, len(set(q)))
        want = (26, 10, 1)
        have = (got["queue_failures"], got["random_failures"], got["calibration_failures"])
        import review as mine
        risky_first = all(mine.LABELS[i]["topic"] in mine.RISKY for i in q[:30])
        tail_pass = all(mine.VERDICTS[i] == "pass" for i in q[30:]) and all(mine.VERDICTS[i] != "pass" for i in q[:30])
        if have != want or not risky_first or not tail_pass:
            return r.failed("review_queue", "30 judge failures (risky topics first, each group in order()), then 10 judge passes in "
                            "order().", {"queue, random, calibration failures": want},
                            {"queue, random, calibration failures": have, "risky first": risky_first, "passes last": tail_pass})
        r.passed("review_queue", "26 real failures in the queue against 10 in a random 40, and one of ten judge passes was wrong: "
                 "the calibration sample that keeps the judge's numbers honest.")
    r.task("review_queue", check)
