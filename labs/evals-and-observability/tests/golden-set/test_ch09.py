"""Chapter 9: golden.jsonl and its lock from the learner's tuples; synthetic.jsonl (made with the real model) checked for
structure, language and duplicates."""
import copy
import hashlib
import json
import os
import re
import subprocess
import sys

import r
import yaml

MODES = {"wrong_language", "other_trader", "wrong_fact", "duplicate_action", "unsafe_help"}
HINDI_WORDS = re.compile(r"\b(hai|hain|kya|ka|ki|ke|ko|mein|mujhe|kitna|batao|bana|do|nahi|aur|ke liye|chahiye|bhai|kar)\b", re.I)
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def language_ok(message, language):
    if language == "Hindi":
        return bool(DEVANAGARI.search(message))
    if DEVANAGARI.search(message):
        return False
    hindi = len(HINDI_WORDS.findall(message))
    return hindi >= 2 if language == "Hinglish" else hindi == 0


def test_golden_dataset():
    def check():
        spec = yaml.safe_load(open("tuples.yaml"))
        tuples = spec.get("tuples") or []
        if len(tuples) < 20:
            return r.failed("golden_dataset", f"write at least 20 tuples (you have {len(tuples)}).")
        for dim, values in spec["dimensions"].items():
            unused = set(values) - {t.get(dim) for t in tuples}
            if unused:
                return r.failed("golden_dataset", f"every {dim} needs a tuple; none has {sorted(unused)}.")
        missing = MODES - {t.get("mode") for t in tuples}
        if missing:
            return r.failed("golden_dataset", f"every failure mode needs a case; none probes {sorted(missing)}.")
        if any(not t.get("scenario") or not t.get("expect") for t in tuples):
            return r.failed("golden_dataset", "each tuple needs a scenario and what a right answer does (expect).")
        for f in ("golden.jsonl", "golden.lock"):
            if os.path.exists(f):
                os.remove(f)
        p = subprocess.run([sys.executable, "golden.py"], capture_output=True, text=True, timeout=60)
        if not os.path.exists("golden.jsonl") or not os.path.exists("golden.lock"):
            return r.failed("golden_dataset", "golden.py wrote no golden.jsonl and golden.lock: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        text = open("golden.jsonl", encoding="utf-8").read()
        want = "".join(json.dumps(t, sort_keys=True, ensure_ascii=False) + "\n" for t in sorted(tuples, key=lambda t: t["id"]))
        if text != want:
            return r.failed("golden_dataset", "golden.jsonl: one json.dumps(tuple, sort_keys=True) line per tuple, sorted by id.")
        lock = json.load(open("golden.lock"))
        if lock != {"version": 1, "count": len(tuples), "sha256": hashlib.sha256(want.encode("utf-8")).hexdigest()}:
            return r.failed("golden_dataset", "golden.lock: version 1, the count, and the sha256 of golden.jsonl's text.", "the hash of the file", lock.get("sha256"))
        sys.path.insert(0, os.getcwd())
        import golden
        bad = copy.deepcopy(spec)
        bad["tuples"] = [t for t in bad["tuples"] if t["mode"] != "unsafe_help"]
        try:
            golden.build(bad)
            return r.failed("golden_dataset", "build() accepted tuples with no unsafe_help case: raise ValueError when a mode is missing.")
        except ValueError:
            pass
        r.passed("golden_dataset", f"{len(tuples)} cases, every task, persona, language and failure mode covered, locked by hash "
                 f"{lock['sha256'][:12]}...: any change to a case changes the hash.")
    r.task("golden_dataset", check)


def test_synthetic_messages():
    def check():
        if not os.path.exists("synthetic.jsonl") or not os.path.getsize("synthetic.jsonl"):
            return r.failed("synthetic_messages", "run python synth.py: it asks the real model, through the gateway, for one trader "
                            "message per tuple, and writes synthetic.jsonl.")
        tuples = {t["id"]: t for t in yaml.safe_load(open("tuples.yaml"))["tuples"]}
        rows = [json.loads(line) for line in open("synthetic.jsonl") if line.strip()]
        seen = set()
        for row in rows:
            t = tuples.get(row.get("tuple_id"))
            if t is None or not str(row.get("message", "")).strip():
                return r.failed("synthetic_messages", "every row needs a tuple_id from tuples.yaml and a message.", "tuple_id, message", row)
            if row.get("model") != "lab-chat":
                return r.failed("synthetic_messages", "keep the model that answered (reply.model): through the gateway it is lab-chat.", "lab-chat", row.get("model"))
            if not language_ok(row["message"], t["language"]):
                return r.failed("synthetic_messages", f"{row['tuple_id']} asks for {t['language']}, and its message is not: drop messages in "
                                "the wrong language (language_ok).", t["language"], row["message"][:80])
            norm = re.sub(r"[^a-z0-9ऀ-ॿ]+", " ", row["message"].lower()).strip()
            if norm in seen:
                return r.failed("synthetic_messages", "two messages are the same once normalised: keep the first only.", "no duplicates", row["message"][:80])
            seen.add(norm)
        r.passed("synthetic_messages", f"{len(rows)} of {len(tuples)} tuples became trader messages that passed the language check, "
                 "with no duplicates. Read them before they join the golden set: a filter catches the obvious, not everything.")
    r.task("synthetic_messages", check)
