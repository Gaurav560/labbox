"""Chapter 23: thumbs against the expert's labels, and a salted-hash A/B split of the week with an SRM check and an interval."""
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


def test_thumbs_feedback():
    def check():
        p, got = run("feedback.py", "feedback.json")
        want = {"conversations": 300, "with_feedback": 33, "down": 18, "precision": 0.722, "recall": 0.171, "up_on_fail": 5,
                "down_on_pass": {"rate": 1, "policy": 3, "reminder": 1}}
        if got is None:
            return r.failed("thumbs_feedback", "feedback.py wrote no feedback.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        for k, v in want.items():
            if got.get(k) != v:
                return r.failed("thumbs_feedback", f"{k}: compare each thumb with the expert's label for its conversation.", v, got.get(k))
        r.passed("thumbs_feedback", "33 taps on 300 conversations. A thumbs-down is a real failure 72% of the time, but only 17% of "
                 "failures got one, and five downs fell on correct answers the trader did not want, such as a refusal to backdate.")
    r.task("thumbs_feedback", check)


def test_ab_split():
    def check():
        import ab as mine
        if [mine.arm(c) for c in ("c001", "c002", "c003", "c010")] != ["A" if int(__import__("hashlib").sha256(
                f"prompt-v2-fixed:{c}".encode()).hexdigest()[:8], 16) % 2 == 0 else "B" for c in ("c001", "c002", "c003", "c010")]:
            return r.failed("ab_split", "arm(): the first 8 hex digits of sha256(EXPERIMENT + \":\" + id), even for A.")
        p, got = run("ab.py", "ab.json")
        want = {"n": {"A": 151, "B": 149}, "srm_p": 0.908, "pass_rate": {"A": 0.775, "B": 0.933}, "diff": 0.158,
                "interval": [0.08, 0.236], "p": 0.000109}
        if got is None:
            return r.failed("ab_split", "ab.py wrote no ab.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        for k, v in want.items():
            if got.get(k) != v:
                return r.failed("ab_split", f"{k}: score each arm's conversations with that arm's run; the interval is unpooled, the "
                                "z-test pooled.", v, got.get(k))
        r.passed("ab_split", "151 and 149, as asked for (SRM p 0.908). B passes 93.3% against 77.5%: +15.8 points, interval +8.0 to "
                 "+23.6. Over all 300 conversations the true difference is +12.3: inside the interval, as it should be.")
    r.task("ab_split", check)
