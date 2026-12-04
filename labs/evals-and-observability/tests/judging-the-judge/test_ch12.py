"""Chapter 12: the first judge's metrics recomputed from its recorded verdicts; the learner's frozen test run checked for its
hash, its 30 test ids and its arithmetic (the verdicts themselves come from the learner's run through the gateway)."""
import hashlib
import json
import os
import subprocess
import sys

import r

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/judges/judge_set.json"))}
TEST = sorted(i for i, x in ITEMS.items() if x["split"] == "test")[:30]


def reference(verdicts, ids):
    human = [ITEMS[i]["human"] for i in ids]
    judged = [verdicts[i] for i in ids]
    tp = sum(h == "pass" and j == "pass" for h, j in zip(human, judged))
    tn = sum(h == "fail" and j == "fail" for h, j in zip(human, judged))
    n = len(ids)
    agree = sum((h == "pass") == (j == "pass") for h, j in zip(human, judged)) / n
    hp, jp = human.count("pass") / n, sum(j == "pass" for j in judged) / n
    chance = hp * jp + (1 - hp) * (1 - jp)
    return {"n": n, "tpr": round(tp / human.count("pass"), 3), "tnr": round(tn / human.count("fail"), 3),
            "kappa": round((agree - chance) / (1 - chance), 3), "unknown": sum(j not in ("pass", "fail") for j in judged)}


def test_judge_metrics():
    def check():
        if os.path.exists("judge_metrics.json"):
            os.remove("judge_metrics.json")
        p = subprocess.run([sys.executable, "metrics.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("judge_metrics.json"):
            return r.failed("judge_metrics", "metrics.py wrote no judge_metrics.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = json.load(open("judge_metrics.json"))
        first = {v["id"]: v["verdict"] for v in map(json.loads, open("/opt/ledgerline/judges/first_judge_on_judge_set.jsonl"))}
        for split in ("train", "dev"):
            want = reference(first, sorted(i for i, x in ITEMS.items() if x["split"] == split))
            if got.get(split) != want:
                g = got.get(split) or {}
                key = next((k for k in want if g.get(k) != want[k]), "n")
                hint = {"tpr": "TPR is judge pass among human pass (pass is the positive class)", "tnr": "TNR is judge fail among human fail",
                        "kappa": "kappa compares human pass with judge pass, chance from both pass shares", "unknown": "count verdicts that are neither pass nor fail",
                        "n": "n is the number of answers in the split"}[key]
                return r.failed("judge_metrics", f"{split}: {key} is off. {hint}.", want[key], g.get(key))
        d = got["dev"]
        r.passed("judge_metrics", f"The team's first judge, measured: on dev it passes {d['tpr']:.0%} of the good answers and fails "
                 f"{d['tnr']:.0%} of the bad ones, kappa {d['kappa']}. Without the reference it is barely better than a coin.")
    r.task("judge_metrics", check)


def test_frozen_test_run():
    def check():
        import judge
        if not os.path.exists("verdicts_test.jsonl") or not os.path.exists("test_metrics.json"):
            return r.failed("frozen_test_run", "run python test_run.py: it freezes your judge and runs it once on 30 test answers with "
                            "the real model.")
        rows = [json.loads(line) for line in open("verdicts_test.jsonl") if line.strip()]
        if [x.get("id") for x in rows] != TEST:
            return r.failed("frozen_test_run", "judge the first 30 test answers, in id order, once each.", "30 test ids", f"{len(rows)} rows")
        got = json.load(open("test_metrics.json"))
        frozen = hashlib.sha256(judge.SYSTEM.encode("utf-8")).hexdigest()
        if got.get("prompt_sha256") != frozen:
            return r.failed("frozen_test_run", "test_metrics.json does not carry the hash of judge.SYSTEM as it is now: the judge changed after "
                            "the test run, or the hash was not of SYSTEM. A test result belongs to one frozen judge.", frozen[:12], str(got.get("prompt_sha256"))[:12])
        want = reference({x["id"]: x["verdict"] for x in rows}, TEST)
        for k, v in want.items():
            if got.get(k) != v:
                return r.failed("frozen_test_run", f"{k} does not follow from verdicts_test.jsonl.", v, got.get(k))
        r.passed("frozen_test_run", f"Your frozen judge (hash {frozen[:12]}...) on 30 unseen answers: TPR {want['tpr']}, TNR {want['tnr']}, "
                 f"kappa {want['kappa']}. These are the numbers to quote for it, and the test split is now used up.")
    r.task("frozen_test_run", check)
