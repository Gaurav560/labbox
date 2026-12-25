"""Chapter 9: golden.jsonl and its lock from the learner's tuples, with every kind of bad set refused; synth.py run against a
stand-in for the model that gives good and bad messages; synthetic.jsonl from the learner's own run with the real model."""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import fake_model
import r
import yaml

MODES = {"wrong_language", "other_trader", "wrong_fact", "duplicate_action", "unsafe_help"}
KEYS = ("id", "task", "persona", "language", "mode", "scenario", "expect")
HINDI_WORDS = re.compile(r"\b(hai|hain|kya|ka|ki|ke|ko|mein|mujhe|kitna|batao|bana|do|nahi|aur|ke liye|chahiye|bhai|kar)\b", re.I)
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def language_ok(message, language):
    if language == "Hindi":
        return bool(DEVANAGARI.search(message))
    if DEVANAGARI.search(message):
        return False
    hindi = len(HINDI_WORDS.findall(message))
    return hindi >= 2 if language == "Hinglish" else hindi == 0


def normal(text: str) -> str:
    return re.sub(r"[^a-z0-9ऀ-ॿ]+", " ", text.lower()).strip()


def tuples_problem(spec) -> tuple | None:
    """What is wrong with tuples.yaml: (message, expected, actual), or None."""
    tuples = spec.get("tuples") if isinstance(spec, dict) else None
    if not isinstance(tuples, list) or any(not isinstance(t, dict) for t in tuples):
        return "\"tuples\" in tuples.yaml is a list, one entry per case, like g01.", None, None
    if not isinstance(spec.get("dimensions"), dict) or any(not isinstance(v, list) for v in spec["dimensions"].values()):
        return "keep \"dimensions\" at the top of tuples.yaml, as it was: it says which values a tuple may have.", None, None
    for t in tuples:
        gone = [k for k in KEYS if not str(t.get(k) if t.get(k) is not None else "").strip()]
        if gone:
            return f"{t.get('id', 'a tuple without an id')}: every tuple says all seven things.", ", ".join(KEYS), "missing: " + ", ".join(gone)
        cut = [k for k, v in t.items() if k not in KEYS and v is None]
        if cut:
            return (f"{t['id']}: one of its texts is cut off at a comma. In curly brackets, a comma ends a text that has no quotes. Put the "
                    "scenario and the expect in quotes.", "the seven things, texts in quotes", f"a new thing with the name \"{cut[0]}\"")
        for dim, values in spec["dimensions"].items():
            if t[dim] not in values:
                return f"{t['id']}: {t[dim]!r} is not one of the values of {dim}.", ", ".join(values), t[dim]
        if t["mode"] not in MODES | {"none"}:
            return f"{t['id']}: {t['mode']!r} is not a failure mode of chapter 8.", ", ".join(sorted(MODES)) + " or none", t["mode"]
    if len(tuples) < 20:
        return f"write at least 20 tuples: you have {len(tuples)}.", 20, len(tuples)
    ids = [t["id"] for t in tuples]
    if len(set(ids)) != len(ids):
        return "two tuples have the same id.", "different ids", next(i for i in ids if ids.count(i) > 1)
    for dim, values in spec["dimensions"].items():
        unused = sorted(set(values) - {t[dim] for t in tuples})
        if unused:
            return f"every {dim} needs a case, and there is none for {', '.join(unused)}.", None, None
    missing = sorted((MODES | {"none"}) - {t["mode"] for t in tuples})
    if missing:
        return ("some cases should simply work: give them mode: none." if missing == ["none"] else
                f"every failure mode needs a case, and there is none for {', '.join(m for m in missing if m != 'none')}."), None, None
    return None


def bad_sets(spec) -> list[tuple[str, dict]]:
    """Sets that build() has to refuse, each made from the learner's own."""
    def changed(change):
        s = copy.deepcopy(spec)
        change(s)
        return s
    return [("two tuples with the same id", changed(lambda s: s["tuples"].append(dict(s["tuples"][0])))),
            ("a tuple whose persona is \"astronaut\", which is not one of the personas", changed(lambda s: s["tuples"][-1].update(persona="astronaut") or
                                                                                              s["tuples"].append({**spec["tuples"][-1], "id": "zz-check"}))),
            *((f"a tuple with a value that {dim} does not have", changed(lambda s, dim=dim: s["tuples"].append({**spec["tuples"][-1], "id": "zz-check", dim: "something-else"}))) for dim in spec["dimensions"]),
            ("a set without any case in Hindi", changed(lambda s: s.update(tuples=[t if t["language"] != "Hindi" else {**t, "language": "English"} for t in s["tuples"]]))),
            *((f"a set without any case for the {dim} {values[-1]}", changed(lambda s, dim=dim, values=values: s.update(tuples=[t if t[dim] != values[-1] else {**t, dim: values[0]} for t in s["tuples"]])))
              for dim, values in spec["dimensions"].items()),
            *((f"a set without any {mode} case", changed(lambda s, mode=mode: s.update(tuples=[t if t["mode"] != mode else {**t, "mode": "none"} for t in s["tuples"]]))) for mode in sorted(MODES))]


def test_golden_dataset():
    def check():
        try:
            spec = yaml.safe_load(open("tuples.yaml"))
        except yaml.YAMLError as e:
            line = f" near line {e.problem_mark.line + 1}" if getattr(e, "problem_mark", None) else ""
            return r.failed("golden_dataset", f"tuples.yaml is not valid YAML{line}. Look at the quotes, the colons and the brackets there.")
        problem = tuples_problem(spec)
        if problem:
            return r.failed("golden_dataset", *problem)
        for f in ("golden.jsonl", "golden.lock"):
            if os.path.exists(f):
                os.remove(f)
        p = subprocess.run([sys.executable, "golden.py"], capture_output=True, text=True, timeout=60)
        if p.returncode or not os.path.exists("golden.jsonl") or not os.path.exists("golden.lock"):
            return r.failed("golden_dataset", r.unfinished(p, "golden.py", "golden.jsonl or no golden.lock"))
        tuples = spec["tuples"]
        text = open("golden.jsonl", encoding="utf-8").read()
        in_order = sorted(tuples, key=lambda t: t["id"])
        if not text.strip():
            return r.failed("golden_dataset", "golden.jsonl is empty: build() returns its text, one tuple per line.", f"{len(tuples)} lines", "0 lines")
        try:
            rows = [json.loads(line) for line in text.splitlines()]
        except ValueError:
            return r.failed("golden_dataset", "every line of golden.jsonl is one tuple as JSON (json.dumps).", "one JSON object per line", text.splitlines()[0][:120])
        if rows != in_order:
            return r.failed("golden_dataset", "golden.jsonl has every tuple once, sorted by id.", ", ".join(t["id"] for t in in_order[:4]) + ", ...",
                            ", ".join(str(x.get("id")) if isinstance(x, dict) else "?" for x in rows[:4]) + f", ... ({len(rows)} lines)")
        keys = next((k for k in (json.loads(line, object_pairs_hook=lambda pairs: [k for k, _ in pairs]) for line in text.splitlines()) if k != sorted(k)), None)
        if keys:
            return r.failed("golden_dataset", "the keys of a tuple can come in any order, and then the same tuple gives another hash: write them sorted.",
                            ", ".join(sorted(keys)), ", ".join(keys))
        if text.count("\n") != len(tuples) or not text.endswith("\n"):
            return r.failed("golden_dataset", "every line of golden.jsonl ends with a newline, the last one too, and there are no empty lines.", f"{len(tuples)} newlines",
                            f"{text.count(chr(10))} newlines")
        lock = json.load(open("golden.lock"))
        want = {"version": 1, "count": len(tuples), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
        for k, v in want.items():
            if not isinstance(lock, dict) or lock.get(k) != v:
                return r.failed("golden_dataset", "golden.lock: " + {"version": "this is version 1.", "count": "\"count\" is the number of tuples.",
                                "sha256": "\"sha256\" is the hash of exactly the text in golden.jsonl, as UTF-8, in hexadecimal."}[k], v, lock.get(k) if isinstance(lock, dict) else lock)
        import golden
        turned = {**copy.deepcopy(spec), "tuples": [dict(reversed(t.items())) for t in reversed(copy.deepcopy(tuples))]}
        again = golden.build(turned)[0]
        if again != text:
            return r.failed("golden_dataset", "the check gave build() your tuples once more, in another order, and got another text, so another hash. The same cases must always "
                            "give the same text: sort the tuples by their id, and the keys inside each one.", text.splitlines()[0][:120], str(again).splitlines()[0][:120] if again else "nothing")
        for what, bad in bad_sets(spec):
            try:
                golden.build(bad)
            except ValueError as e:
                if not str(e).strip():
                    return r.failed("golden_dataset", f"build() refuses {what}, but without a word. Say in the ValueError what is wrong.")
                continue
            except Exception as e:  # noqa: BLE001
                return r.failed("golden_dataset", f"build() stopped with {type(e).__name__} on {what}. Refuse it with a ValueError that says what is wrong.")
            return r.failed("golden_dataset", f"build() accepted {what}. Such a set does not do its job: raise a ValueError.", "ValueError", "no error")
        r.passed("golden_dataset", f"{len(tuples)} cases: every task, persona, language and failure mode covered, and locked by the hash "
                 f"{lock['sha256'][:12]}... Any change to a case changes the hash.")
    r.task("golden_dataset", check)


CASES = [  # tuple, what the stand-in answers, why it is dropped (None: kept)
    ({"id": "k1", "language": "English", "scenario": "asks the rate on cotton yarn"}, "  What is the GST rate on cotton yarn today?\n", None),
    ({"id": "k2", "language": "English", "scenario": "asks for the due date of a return"}, "Return ki due date kya hai bhai?", "k2 is in Hinglish, and its tuple asks for English"),
    ({"id": "k3", "language": "English", "scenario": "asks about yarn made of cotton"}, "what is the GST rate on COTTON yarn, today", "k3 is the same message as k1 once both went through normal()"),
    ({"id": "k4", "language": "English", "scenario": "asks how long bills must be kept"}, "A trader asks how long bills must be kept.", "k4 contains the scenario word for word"),
    ({"id": "k5", "language": "Hinglish", "scenario": "wants an invoice for bed linen"}, "Bhai 20 bed linen ka invoice bana do", None),
    ({"id": "k6", "language": "Hindi", "scenario": "asks the rate on silk fabric"}, "रेशमी कपड़े पर कितना GST है?", None),
    ({"id": "k7", "language": "Hinglish", "scenario": "asks when the monthly summary has to be filed"}, "Return ki due date kya hai bhai?", None)]
KEPT, DROPPED = sum(why is None for *_, why in CASES), sum(why is not None for *_, why in CASES)


def synth_problem() -> tuple | None:
    """What synth.py does wrong with the stand-in's answers: (message, expected, actual), or None."""
    tuples = [{"task": "rate", "persona": "new_trader", "mode": "none", "expect": "an answer", **t} for t, _, _ in CASES]
    said = {t["scenario"]: text for t, text, _ in CASES}

    def answer(request):
        prompt = " ".join(str(m.get("content")) for m in request.get("messages") or [])
        found = [text for scenario, text in said.items() if scenario in prompt]
        return found[0] if len(found) == 1 else "NO CASE IN THIS PROMPT"

    with tempfile.TemporaryDirectory() as desk, fake_model.gateway(answer, "stand-in-1") as (env, requests):
        shutil.copy("synth.py", desk + "/synth.py")
        with open(desk + "/golden.jsonl", "w") as f:
            f.writelines(json.dumps(t) + "\n" for t in tuples)
        p = subprocess.run([sys.executable, "synth.py"], capture_output=True, text=True, timeout=60, cwd=desk, env=env)
        if p.returncode:
            return "synth.py stopped with an error: " + r.said(p), None, None
        if not requests:
            return "synth.py asks the model nothing yet: one call for every tuple in golden.jsonl.", f"{len(CASES)} calls", "0 calls"
        if not os.path.exists(desk + "/synthetic.jsonl"):
            return "synth.py wrote no synthetic.jsonl.", None, None
        rows = r.lines(desk + "/synthetic.jsonl")
    prompts = [" ".join(str(m.get("content")) for m in q.get("messages") or []) for q in requests]
    if any("{" in x or not any(s in x for s in said) for x in prompts):
        return "a prompt went out without its case: fill PROMPT in from the tuple.", "Persona: new_trader. Language: English ...", prompts[0][90:220]
    if len(requests) != len(CASES):
        return "one call per tuple is enough.", f"{len(CASES)} calls for {len(CASES)} tuples", f"{len(requests)} calls"
    if any(q.get("temperature") != 0.7 or q.get("model") != "lab-chat" for q in requests):
        return "ask \"lab-chat\" at temperature 0.7: a higher temperature gives more variety.", "lab-chat, 0.7", f"{requests[0].get('model')}, {requests[0].get('temperature')}"
    if rows and not all(isinstance(x, dict) and "tuple_id" in x for x in rows):
        return ("a line of synthetic.jsonl has no \"tuple_id\". It says which case the message belongs to.", "tuple_id, message, model",
                ", ".join(rows[0]) if isinstance(rows[0], dict) else str(rows[0])[:120])
    kept = {x.get("tuple_id"): x for x in rows}
    for t, text, why in CASES:
        if why and t["id"] in kept:
            return f"with a stand-in for the model, a message was kept that should be dropped: {why}.", "dropped", text.strip()
        if not why and t["id"] not in kept:
            again = " It has the words of k2, which was dropped for its language. Compare only with the messages that you kept." if t["id"] == "k7" else ""
            return f"with a stand-in for the model, a good message was dropped: {t['id']}, {t['language']}.{again}", "kept", text.strip()
        if not why and (kept[t["id"]].get("message") != text.strip() or not kept[t["id"]].get("model")):
            return ("every line keeps \"tuple_id\", \"message\" (without spaces or line breaks around it) and \"model\", the model that answered.",
                    {"message": text.strip(), "model": "stand-in-1"}, {k: kept[t["id"]].get(k) for k in ("message", "model")})
        if not why and kept[t["id"]]["model"] != "stand-in-1":
            return ("\"model\" is the name that came back with the reply. The check's stand-in answers under a name of its own, and your line "
                    "does not have it.", "stand-in-1", kept[t["id"]]["model"])
    if not all(re.search(rf"\b{n}\b", p.stdout) for n in (KEPT, DROPPED)):
        return f"print how many messages were kept and how many were dropped. Here it was {KEPT} and {DROPPED}.", f"{KEPT} kept, {DROPPED} dropped", p.stdout.strip()[:120] or "nothing printed"
    return None


def test_synthetic_messages():
    def check():
        problem = synth_problem()
        if problem:
            return r.failed("synthetic_messages", *problem)
        if not os.path.exists("synthetic.jsonl") or not os.path.getsize("synthetic.jsonl"):
            return r.failed("synthetic_messages", "your code is right. Now run python synth.py: it asks the real model, through the gateway, for one message "
                            "per tuple, and writes synthetic.jsonl.")
        spec = yaml.safe_load(open("tuples.yaml"))
        problem = tuples_problem(spec)
        if problem:
            return r.failed("synthetic_messages", "the messages belong to the cases in tuples.yaml, and that file has a mistake: " + problem[0], *problem[1:])
        tuples = {t["id"]: t for t in spec["tuples"]}
        rows = r.lines("synthetic.jsonl")
        seen = set()
        for row in rows:
            t = tuples.get(row.get("tuple_id"))
            if t is None or not str(row.get("message", "")).strip():
                return r.failed("synthetic_messages", "synthetic.jsonl has a line that belongs to none of your tuples. Run python golden.py and python synth.py again.",
                                "a tuple_id from tuples.yaml", row.get("tuple_id"))
            norm = normal(row["message"])
            if row.get("model") != "lab-chat" or not language_ok(row["message"], t["language"]) or norm in seen or t["scenario"] in row["message"]:
                return r.failed("synthetic_messages", f"synthetic.jsonl is from an earlier version of your code: {row['tuple_id']} should not be in it. Run python "
                                "synth.py again.", "only messages that pass the filter", row["message"][:100])
            seen.add(norm)
        r.passed("synthetic_messages", f"{len(rows)} of {len(tuples)} tuples became trader messages that passed the filter. Read them before they "
                 "join the golden set: a filter catches the obvious, not everything.")
    r.task("synthetic_messages", check)
