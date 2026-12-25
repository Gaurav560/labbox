"""Chapter 23: thumbs against the expert's labels, and a salted-hash A/B split of the week with an SRM check and an interval."""
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

from scipy import stats

import r

SALT = "prompt-v2-fixed"
FEEDBACK = {"conversations": "How many conversations the week has.",
            "with_feedback": "How many of them have a thumb.",
            "down": "How many thumbs are down.",
            "precision": "Of the thumbs-down, the share on conversations that the expert failed.",
            "recall": "Of all conversations that the expert failed, the share that got a thumbs-down.",
            "up_on_fail": "How many conversations that the expert failed got a thumbs-up.",
            "down_on_pass": "The thumbs-down on conversations that the expert passed, counted by category."}


def close(a, b):
    if isinstance(b, dict):
        return isinstance(a, dict) and set(a) == set(b) and all(close(a[k], b[k]) for k in b)
    if isinstance(b, list):
        return isinstance(a, (list, tuple)) and len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return isinstance(a, (int, float)) and abs(a - b) < 0.0011


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=120)
    return p, (json.load(open(out)) if os.path.exists(out) else None)


def compare(got, want, where):
    """The first key of report() that is off, as the arguments of r.failed()."""
    if not isinstance(got, dict) or any(k not in got for k in want):
        return f"report() has to return a dict with the keys {', '.join(want)}.", list(want), sorted(got) if isinstance(got, dict) else got
    for key, value in want.items():
        mine = {k: v for k, v in got[key].items() if v != 0} if key == "down_on_pass" and isinstance(got[key], dict) else got[key]  # a category without any may stand there as 0
        if not close(mine, value):
            why = FEEDBACK[key]
            if key == "precision" and close(got[key], want["recall"]):
                why += " Yours is the recall."
            return f'{where}, "{key}" is off. {why}', value, got[key]
    long = next((k for k in ("precision", "recall") if r.unrounded(got[k]) is not None), None)
    if long:
        return f'{where}, all numbers are right. The task asks for the two shares with 3 places, and "{long}" has more.', want[long], got[long]


def test_thumbs_feedback():
    def check():
        # nine made-up conversations: 5 failures, one of them with a thumbs-down and one with a thumbs-up; two downs and two ups on good answers
        bad = (1, 2, 5, 7, 8)
        labels = {f"x{n}": {"label": "fail" if n in bad else "pass", "mode": "wrong_fact" if n in bad else None, "critique": "Made up for this check."} for n in range(1, 10)}
        rows = {f"x{n}": {"conversation_id": f"x{n}", "trader_id": "T101", "category": "policy" if n in (3, 4) else "rate", "day": "2026-12-07", "turns": ["A question."], "replies": ["An answer."],
                          "messages": [{"role": "system", "content": "You are Ledgerline."}, {"role": "user", "content": "A question."}, {"role": "assistant", "content": "An answer."}]} for n in range(1, 10)}
        thumbs = [{"conversation_id": c, "trader_id": "T101", "thumb": t} for c, t in (("x3", "down"), ("x1", "down"), ("x2", "up"), ("x4", "down"), ("x6", "up"), ("x9", "up"))]
        here = tempfile.mkdtemp()
        for name, lines in (("rows.jsonl", rows.values()), ("thumbs.jsonl", thumbs)):
            with open(f"{here}/{name}", "w") as f:
                f.writelines(json.dumps(line) + "\n" for line in lines)
        with open(f"{here}/expert.json", "w") as f:
            json.dump(labels, f)
        mine = r.again("feedback.py", {"/opt/ledgerline/datasets/v1.jsonl": f"{here}/rows.jsonl", "/opt/ledgerline/labels/expert.json": f"{here}/expert.json",
                                       "/opt/ledgerline/feedback/thumbs.jsonl": f"{here}/thumbs.jsonl"}, ROWS=rows, LABELS=labels, THUMBS=thumbs)
        wrong = compare(mine.report(), {"conversations": 9, "with_feedback": 6, "down": 3, "precision": 0.333, "recall": 0.2, "up_on_fail": 1, "down_on_pass": {"policy": 2}},
                        "on nine made-up conversations, 5 of them failures, with 3 thumbs down (one on a failure) and 3 up (one on a failure)")
        if wrong:
            return r.failed("thumbs_feedback", *wrong)
        p, got = run("feedback.py", "feedback.json")
        if got is None:
            return r.failed("thumbs_feedback", "report() is right on a small example, but feedback.py wrote no feedback.json: " + r.said(p))
        wrong = compare(got, {"conversations": 300, "with_feedback": 33, "down": 18, "precision": 0.722, "recall": 0.171, "up_on_fail": 5,
                              "down_on_pass": {"rate": 1, "policy": 3, "reminder": 1}}, "for the week")
        if wrong:
            return r.failed("thumbs_feedback", *wrong)
        r.passed("thumbs_feedback", "33 thumbs on 300 conversations. A thumbs-down is a real failure 72% of the time, but only 17% of the failures got one, "
                 "and five downs fell on correct answers that the trader did not want, such as a refusal to backdate an invoice.")
    r.task("thumbs_feedback", check)


def number(text):
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


def split_case(mine):
    """The arms of the week's 300 conversations."""
    if mine.EXPERIMENT != SALT:
        return f"EXPERIMENT in ab.py has another name. This test is called {SALT}.", SALT, mine.EXPERIMENT
    want = {c: "A" if number(f"{SALT}:{c}") % 2 == 0 else "B" for c in mine.OUTCOME["A"]}
    got = {c: mine.arm(c) for c in want}
    if got == want:
        mine.EXPERIMENT = "another-test"
        try:
            again = {c: mine.arm(c) for c in want}
        finally:
            mine.EXPERIMENT = SALT
        wrong = next((c for c in want if again[c] != ("A" if number(f"another-test:{c}") % 2 == 0 else "B")), None)
        if wrong:
            return ("arm() is right for this experiment, but it keeps to the old name after EXPERIMENT has changed, so the next experiment would get the same split. Read "
                    "EXPERIMENT inside the function. As the default value of a parameter it is read only once, when the file is loaded.",
                    f"a new split when EXPERIMENT is another-test, {wrong} for example", "the split of " + SALT if again == want else "another one")
        return None
    why = "The first 8 hex digits of the sha256 of EXPERIMENT, a colon and the id, as a number: even is arm A, odd is arm B."
    if len(set(got.values())) == 1:
        why = "Every conversation gets the same arm. " + why
    elif all(got[c] == ("B" if want[c] == "A" else "A") for c in want):
        why = "Your two arms are exchanged. " + why
    elif all(got[c] == ("A" if number(c) % 2 == 0 else "B") for c in want):
        why = "The salt is missing: yours is the hash of the id alone. " + why
    first = next(c for c in want if got[c] != want[c])
    return f"arm({first!r}) is wrong. {why}", want[first], got[first]


def analysis_case(mine, got):
    """The six numbers of the test, for the split of the week."""
    side = {"A": [], "B": []}
    for c in mine.OUTCOME["A"]:
        a = "A" if number(f"{SALT}:{c}") % 2 == 0 else "B"
        side[a].append(mine.OUTCOME[a][c])
    n, passed = {k: len(v) for k, v in side.items()}, {k: sum(v) for k, v in side.items()}
    rate = {k: passed[k] / n[k] for k in n}
    diff, both = rate["B"] - rate["A"], sum(passed.values()) / 300
    own = math.sqrt(sum(rate[k] * (1 - rate[k]) / n[k] for k in n))
    pooled = math.sqrt(both * (1 - both) * (1 / n["A"] + 1 / n["B"]))
    p = {"own": 2 * stats.norm.sf(abs(diff / own)), "pooled": 2 * stats.norm.sf(abs(diff / pooled))}
    want = {"n": n, "srm_p": 0.908, "pass_rate": {k: round(v, 3) for k, v in rate.items()}, "diff": round(diff, 3),
            "interval": [round(diff - 1.96 * own, 3), round(diff + 1.96 * own, 3)], "p": float(f"{p['pooled']:.3g}")}
    if not isinstance(got, dict) or any(k not in got for k in want):
        return f"analyse() has to return a dict with the keys {', '.join(want)}.", list(want), sorted(got) if isinstance(got, dict) else got
    why = {"n": "It is the number of conversations in each arm.",
           "srm_p": "It is the p-value of the chi-square test on the two numbers in n: is this a fair 50/50 split?",
           "pass_rate": "The conversations of arm A count with their result in OUTCOME[\"A\"], those of arm B with their result in OUTCOME[\"B\"].",
           "diff": "It is the rate of B minus the rate of A.",
           "interval": "It is the difference, 1.96 standard errors down and up. For the interval each arm keeps its own pass rate.",
           "p": "It is the two-sided p-value of z. The test uses the pass rate of both arms together."}
    for key, value in want.items():
        ok = abs(got[key] - value) < 0.02 * value if key in ("p", "srm_p") and isinstance(got[key], (int, float)) else close(got[key], value)
        if ok:
            continue
        note = why[key]
        if key in ("p", "srm_p") and isinstance(got[key], (int, float)) and got[key] == round(p["pooled"] if key == "p" else value, 3):
            note += " Yours is rounded to 3 places, and nothing is left of it. Keep 3 significant digits."
        elif key == "p" and isinstance(got[key], (int, float)):
            for other, what in ((p["own"], "Yours uses each arm's own rate."), (p["pooled"] / 2, "Yours is one-sided: only half of it.")):
                note += " " + what if abs(got[key] - other) < 0.02 * other else ""
        if key == "interval" and close(got[key], [round(diff - 1.96 * pooled, 3), round(diff + 1.96 * pooled, 3)]):
            note += " Yours uses the rate of both arms together."
        return f'analyse(): "{key}" is off. {note}', value, got[key]
    for key, value in want.items():
        if r.unrounded(got[key]) is not None if key not in ("p", "srm_p") else abs(float(f"{got[key]:.3g}") - got[key]) > 1e-9 * abs(got[key]):
            return (f'analyse(): all numbers are right, but "{key}" is not rounded. The task asks for ' + ("3 significant digits." if key in ("p", "srm_p") else "3 places."), value, got[key])


def test_ab_split():
    def check():
        import ab as mine
        wrong = split_case(mine) or analysis_case(mine, mine.analyse())
        if wrong:
            return r.failed("ab_split", *wrong)
        turned = {"A": mine.RUNS["B"], "B": mine.RUNS["A"]}  # the same week with the two versions exchanged: now arm A is the better one, and z is negative
        other = r.again("ab.py", {mine.RUNS["A"]: turned["A"], mine.RUNS["B"]: turned["B"]}, RUNS=turned)
        if other.OUTCOME["A"] != mine.OUTCOME["B"]:
            other.OUTCOME = {"A": mine.OUTCOME["B"], "B": mine.OUTCOME["A"]}
        wrong = analysis_case(other, other.analyse())
        if wrong:
            also = " z is negative here. Two-sided means that a z of -4 is as surprising as a z of 4: take abs(z) before you ask scipy." if wrong[0].startswith('analyse(): "p"') else ""
            return r.failed("ab_split", "analyse() is right for v1 against the repaired v2. The check also exchanged the two versions, so that arm A is the better one. There, " + wrong[0] + also, *wrong[1:])
        p, got = run("ab.py", "ab.json")
        if got is None:
            return r.failed("ab_split", "your functions are right, but ab.py wrote no ab.json: " + r.said(p))
        r.passed("ab_split", "151 and 149 conversations, as asked for (SRM p 0.908). B passes 93.3% against 77.5%: +15.8 points, from +8.0 to +23.6. "
                 "Over all 300 conversations the true difference is +12.3: inside the interval.")
    r.task("ab_split", check)
