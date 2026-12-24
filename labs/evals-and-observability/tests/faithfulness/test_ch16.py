"""Chapter 16: faithfulness.json against the recorded Ragas scores, disagreements() on made-up scores, and compare.json."""
import json
import os
import subprocess
import sys

import r

RECORDED = {"c060": 0.333, "c023": 1.0, "c007": 0.333, "c167": 0.0, "c044": 1.0, "c112": 0.0, "c216": 0.5, "c101": 1.0,
            "c024": 1.0, "x012": 1.0}
# Made-up scores for real items (c112, c060 and x012 were failed by the expert, the others passed), with what they give.
MADE_UP = [({"x012": 1.0, "c060": 0.95, "c216": 0.1, "c007": 0.2, "c112": 0.3, "c024": 0.97}, ["c060", "x012"], ["c007", "c216"], ""),
           ({"c112": 0.9, "c023": 0.6, "c024": 0.59, "x012": 0.89}, ["c112"], ["c024"],
            " A score of exactly 0.9 is still faithful, and a score of exactly 0.6 is not below 0.6."),
           ({"c101": 1.0, "c112": 0.0}, [], [], " When nothing disagrees, both lists are empty.")]


def number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_faithfulness_score():
    def check():
        if os.path.exists("faithfulness.json"):
            os.remove("faithfulness.json")
        p = subprocess.run([sys.executable, "faith.py"], capture_output=True, text=True, timeout=150)
        if not os.path.exists("faithfulness.json"):
            hint = (" The replay server only knows the requests that were recorded: the model is lab-chat, and Ragas needs the item's own question, "
                    "answer and whole list of contexts.") if "not recorded" in (p.stderr + p.stdout) else ""
            return r.failed("faithfulness_score", "faith.py wrote no faithfulness.json: " + r.said(p) + hint)
        got = json.load(open("faithfulness.json"))
        if not isinstance(got, dict) or not got:
            return r.failed("faithfulness_score", "score_all() has to return the score of every item, by its id.", RECORDED, got)
        missing = [k for k in RECORDED if k not in got]
        if missing:
            return r.failed("faithfulness_score", f"these items have no score: {', '.join(missing)}. The keys are the ids of the items.", sorted(RECORDED), sorted(got))
        wrong = next((k for k in RECORDED if not number(got[k]) or abs(got[k] - RECORDED[k]) > 0.0011), None)
        if wrong:
            return r.failed("faithfulness_score", f"the score of {wrong} is not the one that Ragas gives for the recorded calls. Keep the value of the result, "
                            "rounded to 3 places.", RECORDED[wrong], got[wrong])
        r.passed("faithfulness_score", "Ten answers scored by Ragas: c112 (6 HSN digits, against a context that says 4) scores 0.0, as it "
                 "should. So does c167, a correct answer.")
    r.task("faithfulness_score", check)


def test_faithful_but_wrong():
    def check():
        import compare as mine
        for scores, high, low, why in MADE_UP:
            want = {"faithful_but_wrong": high, "correct_but_unfaithful": low}
            got = mine.disagreements(dict(scores))
            if got != want:
                return r.failed("faithful_but_wrong", f"disagreements({scores}) is off.{why} faithful_but_wrong needs a high score and the expert's fail, "
                                "correct_but_unfaithful a low score and the expert's pass; both lists are sorted.", want, got)
        if not os.path.exists("faithfulness.json"):
            p = subprocess.run([sys.executable, "faith.py"], capture_output=True, text=True, timeout=150)
            if not os.path.exists("faithfulness.json"):
                return r.failed("faithful_but_wrong", "compare.py reads faithfulness.json, which faith.py writes: finish the first task. " + r.said(p))
        if os.path.exists("compare.json"):
            os.remove("compare.json")
        p = subprocess.run([sys.executable, "compare.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("compare.json"):
            return r.failed("faithful_but_wrong", "compare.py wrote no compare.json: " + r.said(p))
        got = json.load(open("compare.json"))
        want = {"faithful_but_wrong": ["x012"], "correct_but_unfaithful": ["c007", "c167", "c216"]}
        if got != want:
            return r.failed("faithful_but_wrong", "disagreements() is right, but compare.json is not: run python faith.py again, so that faithfulness.json holds "
                            "the ten scores.", want, got)
        r.passed("faithful_but_wrong", "x012 is perfectly faithful and wrong: it repeats an old handbook page. c007, c167 and c216 are right and "
                 "score low: they give a date, a total and a number of days that no context states word for word.")
    r.task("faithful_but_wrong", check)
