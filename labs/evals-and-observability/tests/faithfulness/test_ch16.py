"""Chapter 16: faithfulness.json against the recorded Ragas scores, and compare.json from them."""
import json
import os
import subprocess
import sys

import r

RECORDED = {"c060": 0.333, "c023": 1.0, "c007": 0.333, "c167": 0.0, "c044": 1.0, "c112": 0.0, "c216": 0.5, "c101": 1.0,
            "c024": 1.0, "x012": 1.0}
ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/faithfulness/items.json"))}


def test_faithfulness_score():
    def check():
        if os.path.exists("faithfulness.json"):
            os.remove("faithfulness.json")
        p = subprocess.run([sys.executable, "faith.py"], capture_output=True, text=True, timeout=300)
        if not os.path.exists("faithfulness.json"):
            err = (p.stderr or p.stdout).strip().splitlines() or ["?"]
            hint = " The replay server has no recording for that request: use llm_factory(\"lab-chat\", client=client) and Faithfulness's ascore with the item's own fields." if "not recorded" in (p.stderr + p.stdout) else ""
            return r.failed("faithfulness_score", "faith.py wrote no faithfulness.json: " + err[-1][:160] + hint)
        got = json.load(open("faithfulness.json"))
        if got != RECORDED:
            k = next((k for k in RECORDED if got.get(k) != RECORDED[k]), None)
            return r.failed("faithfulness_score", f"the scores differ from Ragas's on the recorded calls (first at {k}): score every item, "
                            "rounded to 3 places.", RECORDED.get(k), got.get(k))
        r.passed("faithfulness_score", "Ten answers scored by Ragas: c112 (6 HSN digits, against a context that says 4) scores 0.0, as it "
                 "should. So does c167, a correct answer.")
    r.task("faithfulness_score", check)


def test_faithful_but_wrong():
    def check():
        if not os.path.exists("faithfulness.json"):
            subprocess.run([sys.executable, "faith.py"], capture_output=True, text=True, timeout=300)
        if os.path.exists("compare.json"):
            os.remove("compare.json")
        p = subprocess.run([sys.executable, "compare.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("compare.json"):
            return r.failed("faithful_but_wrong", "compare.py wrote no compare.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = json.load(open("compare.json"))
        want = {"faithful_but_wrong": sorted(i for i, s in RECORDED.items() if s >= 0.9 and ITEMS[i]["expert"] == "fail"),
                "correct_but_unfaithful": sorted(i for i, s in RECORDED.items() if s < 0.6 and ITEMS[i]["expert"] == "pass")}
        if got != want:
            return r.failed("faithful_but_wrong", "faithful_but_wrong: scored at least 0.9 and failed by the expert; correct_but_unfaithful: "
                            "scored below 0.6 and passed by the expert; both sorted.", want, got)
        r.passed("faithful_but_wrong", "x012 is perfectly faithful and wrong: it repeats an old handbook page. c007, c167 and c216 are right and "
                 "score low: they computed a date, a total and a number of days that no context states. Faithfulness measures one thing.")
    r.task("faithful_but_wrong", check)
