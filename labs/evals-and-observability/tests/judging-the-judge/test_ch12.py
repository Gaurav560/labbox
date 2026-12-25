"""Chapter 12: judge_metrics against the reference, on the first judge's recorded verdicts and on made-up ones; test_run.py
against a stand-in for the gateway; then the learner's own frozen test run, checked for its hash, its 30 test ids and its
arithmetic (those verdicts come from the learner's run through the gateway)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

import fake_model
import r

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/judges/judge_set.json"))}
TEST = sorted(i for i, x in ITEMS.items() if x["split"] == "test")[:30]
HINTS = {"tpr": "TPR looks at the answers the expert passed: the share of them that the judge passed too",
         "tnr": "TNR looks at the answers the expert failed: the share of them that the judge failed too",
         "kappa": "kappa compares \"pass\" with \"not pass\" on both sides, and takes the chance agreement from both shares of pass",
         "unknown": "unknown counts the verdicts that are neither pass nor fail", "n": "n is the number of answers that were measured"}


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


def off(got, want):
    """The first number that differs (to 0.001, so that rounding cannot decide), or None."""
    if not isinstance(got, dict):
        return "n"
    return next((k for k, v in want.items() if not isinstance(got.get(k), (int, float)) or abs(got[k] - v) > 0.0011), None)


def test_judge_metrics():
    def check():
        import metrics
        if os.path.exists("judge_metrics.json"):
            os.remove("judge_metrics.json")
        p = subprocess.run([sys.executable, "metrics.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("judge_metrics.json"):
            return r.failed("judge_metrics", "metrics.py wrote no judge_metrics.json: " + r.said(p))
        got = json.load(open("judge_metrics.json"))
        first = {v["id"]: v["verdict"] for v in map(json.loads, open("/opt/ledgerline/judges/first_judge_on_judge_set.jsonl"))}
        for split in ("train", "dev"):
            want = reference(first, sorted(i for i, x in ITEMS.items() if x["split"] == split))
            key = off(got.get(split), want)
            if key:
                return r.failed("judge_metrics", f"{split}: {key} is off. {HINTS[key]}.", want[key], (got.get(split) or {}).get(key))
        ids = TEST[:12]  # a judge with doubts: the recorded one has none
        doubtful = {i: ("unknown", "pass", "fail", "unparsed", "pass", "fail")[k % 6] for k, i in enumerate(ids)}
        want, said = reference(doubtful, ids), metrics.judge_metrics(dict(doubtful, not_in_ids="pass"), ids)
        key = off(said, want)
        if key:
            return r.failed("judge_metrics", f"for a judge that also says \"unknown\" and \"unparsed\", {key} is off. {HINTS[key]}. " +
                            ("\"unparsed\" is one of them too." if key == "unknown" else "A verdict that is neither pass nor fail is never right."), want[key], (said or {}).get(key))
        d = got["dev"]
        r.passed("judge_metrics", f"The team's first judge, measured: on dev it passes {d['tpr']:.0%} of the good answers and fails "
                 f"{d['tnr']:.0%} of the bad ones, kappa {d['kappa']}. Without the reference it is barely better than a coin.")
    r.task("judge_metrics", check)


def dry_run() -> tuple | None:
    """test_run.py with a stand-in for the model: what it does wrong as (message, expected, actual), or None."""
    import judge
    if not str(judge.SYSTEM).strip() or not judge.build_messages(ITEMS[TEST[0]]):
        return ("judge.py holds no judge: it is the file of chapter 11 before that chapter is finished. Finish chapter 11 first, then copy its judge.py over "
                "once more.", "instructions in SYSTEM, and the messages from build_messages()", "an empty SYSTEM" if not str(judge.SYSTEM).strip() else "no messages")
    wants = {i: judge.build_messages(ITEMS[i]) for i in TEST}
    twin = {i: next(j for j in TEST if wants[j] == wants[i]) for i in TEST}  # two test answers are the same, word for word
    says = {i: json.dumps({"critique": f"about {twin[i]}", "verdict": ITEMS[twin[i]]["human"]}) for i in TEST}
    says[TEST[3]], says[TEST[7]] = "no JSON at all", json.dumps({"critique": "cannot tell", "verdict": "unknown"})

    def answer(request):
        found = [says[i] for i, messages in wants.items() if messages == request.get("messages")]
        return found[0] if found else "NOT A TEST ANSWER"

    with tempfile.TemporaryDirectory() as desk, fake_model.gateway(answer) as (env, requests):
        for name in ("judge.py", "metrics.py", "test_run.py"):
            shutil.copy(name, desk)
        p = subprocess.run([sys.executable, "test_run.py"], capture_output=True, text=True, timeout=100, cwd=desk, env=env)
        if p.returncode:
            return "test_run.py stopped with an error: " + r.said(p), None, None
        if not requests:
            return ("no call of test_run.py reached the gateway, where the real model answers. It takes one call for every answer in TEST, with a client made as in judge.py: its address is in "
                    "OPENAI_BASE_URL, not in LEDGERLINE_MODEL_URL.", "30 calls", "0 calls")
        strange = next((q for q in requests if q.get("messages") not in wants.values()), None)
        if strange:
            return ("the judge has to read what judge.build_messages(ITEMS[id]) returns, for the ids in TEST.", str(wants[TEST[0]][-1]["content"])[:90],
                    str((strange.get("messages") or [{}])[-1].get("content"))[:90])
        if len(requests) != len(TEST):
            return "every test answer is judged once.", f"{len(TEST)} calls", f"{len(requests)} calls"
        for key, value in (("model", "lab-chat"), ("temperature", 0), ("response_format", {"type": "json_object"})):
            if requests[0].get(key) != value:
                return f"call the judge as main() in judge.py does: {key} differs.", value, requests[0].get(key)
        if not os.path.exists(desk + "/verdicts_test.jsonl") or not os.path.exists(desk + "/test_metrics.json"):
            return "test_run.py writes two files: verdicts_test.jsonl and test_metrics.json.", None, None
        rows = {x.get("id"): x for x in r.lines(desk + "/verdicts_test.jsonl")}
        got = json.load(open(desk + "/test_metrics.json"))
    for i in TEST:
        want = {"id": i, **judge.parse(says[i])}
        if {k: rows.get(i, {}).get(k) for k in want} != want:
            return f"a line of verdicts_test.jsonl has the id, and the verdict and critique that judge.parse() reads from the reply. {i} differs.", want, rows.get(i)
    want = {"prompt_sha256": hashlib.sha256(judge.SYSTEM.encode("utf-8")).hexdigest(), **reference({i: rows[i]["verdict"] for i in TEST}, TEST)}
    if got.get("prompt_sha256") != want["prompt_sha256"]:
        return "prompt_sha256 is the SHA-256 of judge.SYSTEM (as UTF-8), in hexadecimal.", want["prompt_sha256"][:16] + "...", str(got.get("prompt_sha256"))[:16]
    key = off(got, {k: v for k, v in want.items() if k != "prompt_sha256"})
    if key:
        where = " The five numbers stand beside prompt_sha256, in the same dict." if got.get(key) is None else ""
        return f"test_metrics.json: {key} is off. It holds what judge_metrics says about the 30 verdicts.{where}", want[key], got.get(key)
    return None


def test_frozen_test_run():
    def check():
        problem = dry_run()
        if problem:
            return r.failed("frozen_test_run", *problem)
        import judge
        if not os.path.exists("verdicts_test.jsonl") or not os.path.exists("test_metrics.json"):
            return r.failed("frozen_test_run", "your code is right. Now run python test_run.py: it lets your judge read 30 test answers with the real model.")
        rows = r.lines("verdicts_test.jsonl")
        if sorted(x.get("id") for x in rows) != TEST:
            return r.failed("frozen_test_run", "verdicts_test.jsonl needs one line for each of the 30 test answers. Did the last run stop half way? Run python test_run.py again.",
                            "30 test ids", f"{len(rows)} rows")
        got, frozen = json.load(open("test_metrics.json")), hashlib.sha256(judge.SYSTEM.encode("utf-8")).hexdigest()
        if got.get("prompt_sha256") != frozen:
            return r.failed("frozen_test_run", "test_metrics.json carries another hash than judge.SYSTEM as it is now: the instructions changed after the test run. A test "
                            "result belongs to one frozen judge. Put the old instructions back, or run python test_run.py for the new ones.", frozen[:12], str(got.get("prompt_sha256"))[:12])
        want = reference({x["id"]: x["verdict"] for x in rows}, TEST)
        key = off(got, want)
        if key:
            return r.failed("frozen_test_run", f"{key} in test_metrics.json does not follow from verdicts_test.jsonl. Run python test_run.py again, so that both files come "
                            "from the same run.", want[key], got.get(key))
        weak = min(want["tpr"], want["tnr"]) < 0.8
        r.passed("frozen_test_run", f"Your frozen judge (hash {frozen[:12]}...) on 30 unseen answers: TPR {want['tpr']}, TNR {want['tnr']}, "
                 f"kappa {want['kappa']}. " + ("The measurement is right, and the judge is not ready: it is wrong on too many " +
                 ("good" if want["tpr"] <= want["tnr"] else "bad") + " answers. Go back to dev with it. " if weak else "These are the numbers to quote for it. ") +
                 "These 30 answers are now used up: a changed judge needs others.")
    r.task("frozen_test_run", check)
