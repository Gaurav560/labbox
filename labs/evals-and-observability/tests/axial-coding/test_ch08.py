"""Chapter 8: the learner's taxonomy covers every failing conversation of the sample once; counts and the transition
matrix recomputed from it."""
import json
import os
import re
import subprocess
import sys

import r
import yaml

ROWS = {x["conversation_id"]: x for x in map(json.loads, open("dataset.jsonl"))}
EXPERT = json.load(open("/opt/ledgerline/labels/expert.json"))
FAILING = {x["conversation_id"] for x in map(json.loads, open("review.jsonl")) if EXPERT[x["conversation_id"]]["label"] == "fail"}


def taxonomy():
    t = yaml.safe_load(open("taxonomy.yaml")) or {}
    return t.get("modes") or []


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=60)
    return (json.load(open(out)), None) if os.path.exists(out) else (None, ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])


def test_failure_taxonomy():
    def check():
        modes = taxonomy()
        if not 4 <= len(modes) <= 8:
            return r.failed("failure_taxonomy", "group the failures into 4 to 8 modes: fewer hides different problems, more splits one problem.",
                            "4 to 8 modes", len(modes))
        for m in modes:
            if not re.fullmatch(r"[a-z][a-z0-9_]*", str(m.get("name", ""))) or len(str(m.get("description", ""))) < 20 or not m.get("conversations"):
                return r.failed("failure_taxonomy", "each mode needs a snake_case name, a description a new reviewer could apply (a full "
                                "sentence), and its conversations.", "name, description, conversations", m)
        seen = [c for m in modes for c in m["conversations"]]
        dupes = sorted({c for c in seen if seen.count(c) > 1})
        if dupes:
            return r.failed("failure_taxonomy", "a conversation belongs to one mode: its first failure.", "each once", f"twice: {dupes[:3]}")
        if set(seen) != FAILING:
            missing, extra = sorted(FAILING - set(seen)), sorted(set(seen) - FAILING)
            return r.failed("failure_taxonomy", "the taxonomy covers exactly the failing conversations of the review sample "
                            "(python show_failures.py lists them).", f"{len(FAILING)} conversations",
                            f"missing {missing[:3]}" if missing else f"not failing: {extra[:3]}")
        got, err = run("count_modes.py", "counts.json")
        if got is None:
            return r.failed("failure_taxonomy", "count_modes.py wrote no counts.json: " + err)
        sizes = {m["name"]: len(m["conversations"]) for m in modes}
        want = dict(sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0])))
        if list((got.get("modes") or {}).items()) != list(want.items()) or got.get("failures") != len(FAILING):
            return r.failed("failure_taxonomy", "counts.json: each mode's size, most frequent first, and the number of failures.", want, got.get("modes"))
        if got.get("share") != {k: round(v / len(FAILING), 3) for k, v in want.items()}:
            return r.failed("failure_taxonomy", "\"share\" is each mode's size over all failures, rounded to 3 places.")
        top = next(iter(want))
        r.passed("failure_taxonomy", f"{len(modes)} modes cover the {len(FAILING)} failures; the largest, {top}, is "
                 f"{want[top] / len(FAILING):.0%} of them. Fix that one first.")
    r.task("failure_taxonomy", check)


def test_transition_matrix():
    def check():
        modes = taxonomy()
        if not modes:
            return r.failed("transition_matrix", "write taxonomy.yaml first: the matrix needs each failure's mode.")
        got, err = run("transitions.py", "transitions.json")
        if got is None:
            return r.failed("transition_matrix", "transitions.py wrote no transitions.json: " + err)
        want = {}
        for m in modes:
            for c in m["conversations"]:
                step = ROWS[c]["tools"][-1] if ROWS[c]["tools"] else "start"
                want.setdefault(step, {})
                want[step][m["name"]] = want[step].get(m["name"], 0) + 1
        if got != want:
            step = next((s for s in want if got.get(s) != want[s]), next(iter(want)))
            return r.failed("transition_matrix", f"the row for {step} is off: count each failure under the last tool its conversation "
                            "used (or start).", want.get(step), got.get(step))
        r.passed("transition_matrix", "Every failure placed after the last step before it. Read it by rows: a failure mode that "
                 "only ever follows one tool points at that tool.")
    r.task("transition_matrix", check)
