"""Chapter 6: dataset.jsonl and review.jsonl, compared with the reference built from the same week of traces."""
import json
import os
import subprocess
import sys

import r
import reference06

WEEK = "/opt/ledgerline/traces/week_full.jsonl"
REF = reference06.rows(WEEK)


def test_traces_to_dataset():
    def check():
        if os.path.exists("dataset.jsonl"):
            os.remove("dataset.jsonl")
        p = subprocess.run([sys.executable, "to_dataset.py", WEEK], capture_output=True, text=True, timeout=120)
        if not os.path.exists("dataset.jsonl"):
            return r.failed("traces_to_dataset", "to_dataset.py wrote no dataset.jsonl: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = [json.loads(line) for line in open("dataset.jsonl")]
        if [g.get("conversation_id") for g in got] != [x["conversation_id"] for x in REF]:
            return r.failed("traces_to_dataset", "one row per conversation id (gen_ai.conversation.id), sorted by id.", f"{len(REF)} rows, c001 first",
                            f"{len(got)} rows" + (f", {got[0].get('conversation_id')} first" if got else ""))
        for want, g in zip(REF, got):
            for k in ("trader_id", "tools", "retrieved", "tool_errors", "turns", "input_tokens", "output_tokens"):
                if g.get(k) != want[k]:
                    return r.failed("traces_to_dataset", f"{want['conversation_id']}: \"{k}\" is not what its spans say.", want[k], g.get(k))
            if abs((g.get("duration_ms") or 0) - want["duration_ms"]) > 0.11:
                return r.failed("traces_to_dataset", f"{want['conversation_id']}: duration_ms adds the turns' durations.", want["duration_ms"], g.get("duration_ms"))
            if g.get("messages") != want["messages"]:
                return r.failed("traces_to_dataset", f"{want['conversation_id']}: \"messages\" is the input messages of the chat span that ended "
                                "last, then its output messages.", f"{len(want['messages'])} messages", f"{len(g.get('messages') or [])} messages")
        errors = sum(1 for x in REF if x["tool_errors"])
        r.passed("traces_to_dataset", f"300 conversations from {sum(x['turns'] for x in REF)} traces, with their messages (PAN masked), tools, "
                 f"handbook sections, tokens and time; {errors} had a tool return an error.")
    r.task("traces_to_dataset", check)


def test_review_sample():
    def check():
        if not os.path.exists("dataset.jsonl"):
            return r.failed("review_sample", "finish to_dataset.py first: the sample is chosen from dataset.jsonl.")
        if os.path.exists("review.jsonl"):
            os.remove("review.jsonl")
        p = subprocess.run([sys.executable, "review_sample.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("review.jsonl"):
            return r.failed("review_sample", "review_sample.py wrote no review.jsonl: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = [json.loads(line) for line in open("review.jsonl")]
        want = reference06.sample(REF)
        if len(got) != 100 or len({g["conversation_id"] for g in got}) != 100:
            return r.failed("review_sample", "100 different conversations: 20 targeted, then 80 random.", 100, len({g.get("conversation_id") for g in got}))
        for w, g in zip(want, got):
            if g != w:
                return r.failed("review_sample", f"the sample differs at {w['conversation_id']} ({w['why']}): targeted first in the order "
                                "expensive, slow, tool_error, then random.Random(42).sample over the sorted rest.", w, g)
        r.passed("review_sample", "100 conversations to read: the 7 most expensive, the 7 slowest, 6 with a tool error, and 80 at random.")
    r.task("review_sample", check)
