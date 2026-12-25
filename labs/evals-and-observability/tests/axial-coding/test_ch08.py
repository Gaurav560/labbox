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


def taxonomy() -> tuple[list, str | None]:
    """The modes, or what is wrong with the file."""
    try:
        t = yaml.safe_load(open("taxonomy.yaml"))
    except yaml.YAMLError as e:
        line = f" near line {e.problem_mark.line + 1}" if getattr(e, "problem_mark", None) else ""
        return [], f"taxonomy.yaml is not valid YAML{line}. Look at the indentation, the colons and the brackets there."
    modes = (t or {}).get("modes") if isinstance(t, dict) or not t else None
    if not isinstance(modes or [], list) or any(not isinstance(m, dict) for m in modes or []):
        return [], "\"modes\" in taxonomy.yaml is a list, and every entry starts with \"- name:\"."
    return modes or [], None


def run(script, out):
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=60)
    if p.returncode or not os.path.exists(out):
        return None, r.unfinished(p, script, out)
    return json.load(open(out)), None


def counted(modes: list) -> dict:
    sizes = {m["name"]: len(m["conversations"]) for m in modes}
    ordered = dict(sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0])))
    total = sum(sizes.values())
    return {"modes": ordered, "failures": total, "share": {k: round(v / total, 3) for k, v in ordered.items()}}


def wrong_count(got, want: dict, where: str) -> bool:
    if not isinstance(got, dict) or got.get("modes") != want["modes"]:
        r.failed("failure_taxonomy", f"{where}: \"modes\" has the size of every mode, by its name.", want["modes"], got.get("modes") if isinstance(got, dict) else got)
    elif list(got["modes"]) != list(want["modes"]):
        r.failed("failure_taxonomy", f"{where}: the most frequent mode comes first, and modes of the same size follow each other by name.",
                 list(want["modes"]), list(got["modes"]))
    elif got.get("failures") != want["failures"]:
        r.failed("failure_taxonomy", f"{where}: \"failures\" is the number of failing conversations in all modes together.", want["failures"], got.get("failures"))
    elif got.get("share") != want["share"]:
        r.failed("failure_taxonomy", f"{where}: \"share\" is the size of each mode divided by all failures, rounded to 3 places.", want["share"], got.get("share"))
    else:
        return False
    return True


def test_failure_taxonomy():
    def check():
        modes, problem = taxonomy()
        if problem:
            return r.failed("failure_taxonomy", problem)
        if not 4 <= len(modes) <= 8:
            return r.failed("failure_taxonomy", "group the failures into 4 to 8 modes: fewer hides different problems, more splits one problem.",
                            "4 to 8 modes", len(modes))
        for m in modes:
            if not re.fullmatch(r"[a-z][a-z0-9_]*", str(m.get("name", ""))):
                return r.failed("failure_taxonomy", "a mode's name is in snake_case: small letters, digits and underscores.", "like wrong_platform", m.get("name"))
            about = str(m.get("description") or "").strip()
            if len(about) < 20 and len(about.split()) < 3:
                return r.failed("failure_taxonomy", f"{m['name']}: a new reviewer decides with the description alone. Write a full sentence.",
                                "a sentence", m.get("description"))
            if not isinstance(m.get("conversations"), list) or not m["conversations"]:
                return r.failed("failure_taxonomy", f"{m['name']}: \"conversations\" is a list of ids in square brackets, with at least one.", "[c001, c002]", m.get("conversations"))
        names = [m["name"] for m in modes]
        if len(set(names)) != len(names):
            return r.failed("failure_taxonomy", "two modes have the same name.", "different names", [n for n in names if names.count(n) > 1][0])
        seen = [str(c) for m in modes for c in m["conversations"]]
        dupes = sorted({c for c in seen if seen.count(c) > 1})
        if dupes:
            return r.failed("failure_taxonomy", "a conversation belongs to one mode: that of its first failure.", "each once", f"twice: {', '.join(dupes[:3])}")
        missing, extra = sorted(FAILING - set(seen)), sorted(set(seen) - FAILING)
        glued = next((c for c in extra if " " in c.strip()), None)
        if glued:
            return r.failed("failure_taxonomy", f"\"{glued}\" stands there as one id: a comma is missing between two of them.", glued.replace(" ", ", "), glued)
        if extra:
            return r.failed("failure_taxonomy", "only the failing conversations of the hundred belong here (python show_failures.py lists them).",
                            f"{len(FAILING)} conversations", f"not a failure of the hundred: {', '.join(extra[:3])}")
        if missing:
            return r.failed("failure_taxonomy", "every failing conversation of the hundred needs a mode (python show_failures.py lists them).",
                            f"{len(FAILING)} conversations", f"{len(set(seen))}, without {', '.join(missing[:3])}")
        import count_modes
        example = [{"name": "late_bus", "conversations": ["b1"]}, {"name": "wrong_stop", "conversations": ["b2", "b3", "b4"]}, {"name": "closed_road", "conversations": ["b5"]}]
        try:
            ours = count_modes.count({"modes": example})
        except KeyError as e:
            return r.failed("failure_taxonomy", f"the check gave count() a small taxonomy of its own, with three modes and the ids b1 to b5, and count() stops with KeyError: {e}. It has to count what "
                            "stands in the taxonomy that it gets, and needs nothing else.", counted(example), f"KeyError: {e}")
        if wrong_count(ours, counted(example), "a small taxonomy of our own"):
            return
        got, err = run("count_modes.py", "counts.json")
        if got is None:
            return r.failed("failure_taxonomy", err)
        want = counted(modes)
        if wrong_count(got, want, "counts.json"):
            return
        top = next(iter(want["modes"]))
        short = [m["name"] for m in modes if len(str(m["description"]).strip()) < 20]
        r.passed("failure_taxonomy", f"{len(modes)} modes cover the {len(FAILING)} failures; the largest, {top}, is {want['modes'][top] / len(FAILING):.0%} of "
                 "them. Weigh how often against how harmful before you decide what to fix first."
                 + (f" One thing to improve: the description of {', '.join(short)} is very short, and a new reviewer decides with it alone." if short else ""))
    r.task("failure_taxonomy", check)


def test_transition_matrix():
    def check():
        modes, problem = taxonomy()
        if problem:
            return r.failed("transition_matrix", problem)
        if not modes or any(not isinstance(m.get("conversations"), list) or not set(map(str, m["conversations"])) <= set(ROWS) for m in modes):
            return r.failed("transition_matrix", "finish taxonomy.yaml first: the grid needs the mode of every failing conversation.")
        got, err = run("transitions.py", "transitions.json")
        if got is None:
            return r.failed("transition_matrix", err)
        want = {}
        for m in modes:
            for c in m["conversations"]:
                step = ROWS[c]["tools"][-1] if ROWS[c]["tools"] else "start"
                want.setdefault(step, {})
                want[step][m["name"]] = want[step].get(m["name"], 0) + 1
        if not got:
            return r.failed("transition_matrix", "matrix() returned an empty grid.", want, got)
        if isinstance(got, dict) and all(isinstance(line, dict) for line in got.values()):  # a full grid, with its zeros, says the same
            got = {step: {m: n for m, n in line.items() if n != 0} for step, line in got.items()}
            got = {step: line for step, line in got.items() if line}
        if got != want:
            step = next((s for s in want if got.get(s) != want[s]), None)
            if step is None:
                extra = sorted(set(got) - set(want))[0]
                return r.failed("transition_matrix", f"there should be no row for {extra}: no failing conversation ended with it.", sorted(want), sorted(got))
            what = "conversations that used no tool stand in the row \"start\"" if step == "start" else f"the row {step} counts the failures whose last tool was {step}"
            return r.failed("transition_matrix", what + ".", want[step], got.get(step))
        r.passed("transition_matrix", "Every failure stands in the row of the last step before it. Read it by rows: a failure mode that "
                 "only ever follows one tool points at that tool.")
    r.task("transition_matrix", check)
