"""Chapter 11 (model tasks): the judge's instructions and messages, its train verdicts, and the pairwise run's records.
The verdicts come from the learner's own run through the gateway; the check reads them, it cannot repeat them offline."""
import json
import os

import r

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/judges/judge_set.json"))}
TRAIN = sorted(i for i, x in ITEMS.items() if x["split"] == "train")
PAIRS = [p["id"] for p in json.load(open("/opt/ledgerline/judges/pairs.json"))]


def test_rate_card_judge():
    def check():
        import judge
        system = judge.SYSTEM.lower()
        for word, why in (("json", "ask for JSON, so verdicts can be read by code"), ("critique", "ask for a critique before the verdict"),
                          ("unknown", "allow \"unknown\" when the reference does not decide it"), ("fail", "name the verdicts pass and fail")):
            if word not in system:
                return r.failed("rate_card_judge", f"SYSTEM should {why}.")
        item = ITEMS[TRAIN[0]]
        msgs = judge.build_messages(item)
        text = json.dumps(msgs, ensure_ascii=False)
        if not msgs or msgs[0].get("role") != "system" or any(part[:40] not in text for part in (item["question"], item["context"], item["reply"])):
            return r.failed("rate_card_judge", "build_messages: the system message, then a user message with the question, the reference "
                            "(item[\"context\"]) and the answer (item[\"reply\"]).")
        if not os.path.exists("verdicts_train.jsonl"):
            return r.failed("rate_card_judge", "run python judge.py: it judges the 20 train answers with the real model and writes "
                            "verdicts_train.jsonl.")
        rows = [json.loads(line) for line in open("verdicts_train.jsonl") if line.strip()]
        if sorted(x.get("id") for x in rows) != TRAIN:
            return r.failed("rate_card_judge", "verdicts_train.jsonl needs one verdict per train answer.", f"{len(TRAIN)} ids", f"{len(rows)} rows")
        bad = [x["id"] for x in rows if x.get("verdict") not in ("pass", "fail", "unknown") or not x.get("critique")]
        if len(bad) > 2:
            return r.failed("rate_card_judge", "most verdicts came back without a critique or with an unreadable verdict: check the "
                            "instructions ask for exactly that JSON.", "pass, fail or unknown, with a critique", f"{len(bad)} unreadable")
        agree = sum(1 for x in rows if x["verdict"] == ITEMS[x["id"]]["human"])
        r.passed("rate_card_judge", f"Your judge read 20 train answers and agreed with the labels on {agree}. Read its critiques where "
                 "it disagreed: the next chapter measures it properly, on answers you did not tune it on.")
    r.task("rate_card_judge", check)


def test_pairwise_flips():
    def check():
        if not os.path.exists("pairwise.json"):
            return r.failed("pairwise_flips", "run python pairwise.py: it asks the pairwise judge about ten pairs, in both orders.")
        data = json.load(open("pairwise.json"))
        rows = data.get("pairs") or []
        if sorted(x.get("id") for x in rows) != sorted(PAIRS):
            return r.failed("pairwise_flips", "one record per pair in /opt/ledgerline/judges/pairs.json.", len(PAIRS), len(rows))
        for x in rows:
            if x.get("ab") not in ("A", "B") or x.get("ba") not in ("A", "B"):
                return r.failed("pairwise_flips", f"{x.get('id')}: \"ab\" and \"ba\" keep the judge's raw answers, A or B.", "A or B", (x.get("ab"), x.get("ba")))
            want_ab = "v1" if x["ab"] == "A" else "v2"
            want_ba = "v1" if x["ba"] == "B" else "v2"
            if x.get("winner_ab") != want_ab or x.get("winner_ba") != want_ba or x.get("flip") != (want_ab != want_ba):
                return r.failed("pairwise_flips", f"{x['id']}: with v1 shown first, A means v1; with v2 shown first, B means v1. "
                                "flip is True when the two winners differ.", {"winner_ab": want_ab, "winner_ba": want_ba},
                                {"winner_ab": x.get("winner_ab"), "winner_ba": x.get("winner_ba")})
        flips = sum(x["flip"] for x in rows)
        if data.get("flips") != flips:
            return r.failed("pairwise_flips", "\"flips\" counts the pairs whose winner changed with the order.", flips, data.get("flips"))
        firsts = sum(1 for x in rows if x["flip"] and x["ab"] == x["ba"] == "A")
        r.passed("pairwise_flips", f"{flips} of 10 verdicts changed when the order changed" +
                 (f", {firsts} of them by always choosing the answer shown first." if firsts else ".") +
                 " Only the pairs that win in both orders say anything about the answers.")
    r.task("pairwise_flips", check)
