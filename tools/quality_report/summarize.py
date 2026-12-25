"""Fills data/summary.json from the test results, so the report's table and lab texts are counted, not typed.

  python tools/quality_report/summarize.py <folder with verify/ and browser results> [--first first.html --last last.html]

It reads data/{syllabus,learner,learner2,fixes,answers}/<lab>.json, data/learner3/<lab>.<job>.json, data/verdicts.json (one or two plain sentences per lab, and
problems that are still open, written by whoever checked the repairs) and the printed results of test-lab, the lesson
commands, the jump test and the browser test."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

HERE = Path(__file__).parent
DATA = HERE / "data"
LABS = HERE.parents[1] / "labs"
sys.path.insert(0, str(HERE))
from build import GROUPS, after_repair, answers, blind, core, load, marks, third  # noqa: E402

SAID = {"stuck": ("place where a learner got stuck", "places where a learner got stuck"),
        "check too strict": ("check that refused a right answer", "checks that refused right answers"),
        "check too loose": ("check that let a wrong answer pass", "checks that let wrong answers pass"),
        "untrue": ("statement that was not true (any more)", "statements that were not true (any more)"),
        "task": ("task that was unclear or gave its answer away", "tasks that were unclear or gave their answer away"),
        "version": ("part that was out of date", "parts that were out of date"),
        "model": ("place tied to the AI model that is being switched off", "places tied to the AI model that is being switched off"),
        "quiz": ("repair of the quiz questions", "repairs of the quiz questions"), "other": ("smaller repair", "smaller repairs")}


def last(path: Path, pattern: str) -> re.Match | None:
    if not path.is_file():
        return None
    found = list(re.finditer(pattern, path.read_text(errors="replace")))
    return found[-1] if found else None


def results(lab: str, s: Path) -> dict:
    """What the automatic tests printed for the repaired lab."""
    out: dict = {}
    test = s / "verify" / f"{lab}.test"
    if test.is_file():
        solved = re.findall(r"^\s+(\S+) solution (\d+)/(\d+) passed", test.read_text(errors="replace"), re.M)
        out["tasks_passed"], out["tasks_tested"] = sum(int(a) for _, a, _ in solved), sum(int(b) for *_, b in solved)
        out["test_ok"] = bool(last(test, r"✓ \S+: starter fails every task, solution passes every task"))
    if m := last(s / "verify" / f"{lab}.cmds", r"(\d+) commands; need the real model (\d+); to look at (\d+)"):
        out["commands"], out["commands_ai"], out["commands_open"] = (int(x) for x in m.groups())
    if m := last(s / "verify" / f"{lab}.jump", r"(\d+) of (\d+) chapters work when opened first"):
        out["alone"], out["chapters"] = int(m[1]), int(m[2])
    for name in ("browser", "browser_ukiyo"):
        f = s / name / f"{lab}.json"
        if f.is_file():
            r = json.loads(f.read_text())
            out[name] = [sum(not c["problems"] for c in r), len(r)]
    if (f := s / "after_break" / f"{lab}.json").is_file():
        r = json.loads(f.read_text())
        out["break"] = [sum(not c["again"] for c in r), len(r)]  # "again": still refused after starting one's own app again
        out["break_app"] = sum(bool(c["after"]) and not c["again"] for c in r)
    return out


def numbers(tests: dict, size: dict, s: Path, state: dict) -> dict:
    """The figures of the first page. A test that has not run for every lab says so in its own sentence."""
    n = len(tests)

    def share(have: str, of: str, what: str) -> str:
        done = [t for t in tests.values() if have in t]
        good, every = sum(t[have] for t in done), sum(t[of] for t in done)
        return f"{good} of {every} {what} in {len(done)} of {n} labs"

    def pairs(name: str, what: str) -> str:
        done = [t[name] for t in tests.values() if name in t]
        return f"{sum(a for a, _ in done)} of {sum(b for _, b in done)} {what} in {len(done)} of {n} labs" if done else "not run yet"

    fixes = [f for f in (load("fixes", l) for l in tests) if f]
    every = [x for f in fixes for x in f["fixed"]]
    rounds = {k: [m for m in (marks(load(k, l)) for l in tests) if m] for k in ("learner", "learner2")}
    said = {k: f"{sum(m['high'] for m in v)} serious, {sum(m['medium'] for m in v)} medium and {sum(m['low'] for m in v)} small problems "
               f"in {sum(m['chapters'] for m in v)} chapters of {len(v)} labs" for k, v in rounds.items()}
    second = [l for l in tests if load("learner2", l) and any(x.get("round") == 2 for x in (load("fixes", l) or {"fixed": []})["fixed"])]
    reset = {m[1] for f in [*s.glob("reset*.log"), *s.glob("browser_run*.log")] for m in re.finditer(r"✓.* (\S+): Reset lab", f.read_text(errors="replace")) if m[1] in tests}
    rest = [third(l) for l in tests]
    t3 = {k: sum(r[k] for r in rest) for k in rest[0]}
    tried = {k: sum(answers(l)[k] for l in tests) for k in ("right", "right_bad", "wrong", "wrong_bad")}
    taken = t3["chapters"] + sum(m["chapters"] for v in rounds.values() for m in v)
    first = [core(load("syllabus", l))[0] for l in tests]
    after = [core(a)[0] for a in (after_repair(l) for l in tests) if a]
    for t in tests.values():
        if "commands" in t:
            t["commands_ok"] = t["commands"] - t["commands_open"]
    return {"LABS": n, "CHAPTERS": sum(c for c, _ in size.values()), "TASKS": sum(t for _, t in size.values()), "REPAIRS": len(every),
            "UNTRUE": sum(x["kind"] == "untrue" for x in every), "COURSES": sum(len(load("syllabus", l)["courses"]) for l in tests),
            "R_TASKS": share("tasks_passed", "tasks_tested", "tasks"), "R_COMMANDS": share("commands_ok", "commands", "commands"),
            "R_ALONE": share("alone", "chapters", "chapters"), "R_BREAK": pairs("break", "chapters") + (f" (in {n_app} of them the learner first starts the own app again; Check says how)"
                                                       if (n_app := sum(t.get("break_app", 0) for t in tests.values())) else ""), "R_BROWSER": pairs("browser", "chapters"),
            "R_BROWSER_NEW": pairs("browser_ukiyo", "chapters"),
            "R_LEARNERS": f"Before: {said['learner']}. After the first repairs, other testers took other chapters: {said['learner2']}. "
                          + ("Those were repaired as well." if len(second) == len(rounds["learner2"]) else f"In {len(second)} of these labs they are repaired as well, in the others the work goes on."),
            "R_THIRD": f"{t3['chapters']} chapters, {t3['first']} of {t3['tasks']} tasks solved at the first try from the lesson alone. Found: {t3['high']} serious, "
                       f"{t3['medium']} medium and {t3['low']} small problems.",
            "TAKEN": taken,
            "R_ANSWERS": f"{tried['right']} right answers written in other ways ({tried['right_bad']} were refused before the repairs) and {tried['wrong']} wrong ones "
                         f"({tried['wrong_bad']} were accepted before the repairs).",
            "R_BLIND": blind_words(blind()),
            "R_FAIR": fair_words(),
            "R_WORDS": sentence_words(),
            "R_STEP": step_words(),
            "R_CHALLENGES": challenge_words(),
            "R_RESET": f"{len(reset)} of {n} labs",
            "R_COVERAGE": f"{sum(first) / len(first):.0f}% of the core topics before, {sum(after) / len(after):.0f}% after ({len(after)} of {n} labs checked again)" if after
            else f"{sum(first) / len(first):.0f}% of the core topics",
            "READY": sum(x["tone"] == "ok" for x in state.values()), "GAPS": sum(x["tone"] == "gaps" for x in state.values()),
            "NOT_READY": sum(x["tone"] == "no" for x in state.values())}


def fair_words() -> str:
    """Somebody read every message that the checks got in these days, as the learner's advocate."""
    labs = [x for f in sorted((DATA / "fair").glob("*.json")) for x in json.loads(f.read_text())["labs"]]
    now = Counter("text" if "text" in c["now"] else "message" if "message" in c["now"] else "pass" for x in labs for c in x["changed"])
    return (f"{sum(x['messages_read'] for x in labs):,} messages read in {len(labs)} labs. {now['pass']} kinds of answers that work, and were refused for a small thing, pass now, most of them with a remark. "
            f"{now['text']} demands stand in the task's text now, where the learner can read them first. {now['message']} messages were reworded.") if labs else "not run yet"


def step_words() -> str:
    """Tasks whose text says only what must come out: new ones, and later ones that lost their steps (answers/<lab>-7.json)."""
    tasks = [(json.loads(f.read_text())["lab"], t) for f in sorted((DATA / "answers").glob("*-7.json")) for t in json.loads(f.read_text())["tasks"]]
    new = [(lab, t) for lab, t in tasks if t["note"].startswith("new task")]
    if not new:
        return "not done yet"
    right, wrong = (sum(t[k] for _, t in new) for k in ("right_tried", "wrong_tried"))
    return (f"{len(new)} new tasks in {len({lab for lab, _ in new})} labs, and {len(tasks) - len(new)} later tasks that no longer say how. The new ones were tried with {right} right answers of different kinds and "
            f"{wrong} wrong ones before a learner sees them; Check judges all of them rightly.")


def challenge_words() -> str:
    """The hidden lab behind the Challenges page: 20 daily and 6 weekly coding tasks (answers/challenges.json and challenges-2.json)."""
    tasks = [t for f in sorted((DATA / "answers").glob("challenges*.json")) for t in json.loads(f.read_text())["tasks"]]
    n = lambda k: sum(t.get(k, 0) or 0 for t in tasks)
    return (f"{len(tasks)} challenges. {n('right_tried')} right answers: {n('right_refused_before_repair')} were refused before the repairs. {n('wrong_tried')} wrong ones: "
            f"{n('wrong_accepted_before_repair')} passed before the repairs. Check judges all of them rightly now.") if tasks else "not run yet"


def fresh_words() -> str:
    """The checks were repaired with the same sentences, so new ones say more: data/words_fresh.json."""
    if not (DATA / "words_fresh.json").is_file():
        return ""
    f = json.loads((DATA / "words_fresh.json").read_text())
    return (f" These numbers flatter the checks, because the same sentences were used for the repair. So somebody else wrote new and unusual ones for {f['tasks']} of these tasks, {f['tried']} in all. "
            f"{f['first']} of them were refused at first sight, and {f['first'] - f['now']} of those pass since. The other {f['rightly']} are refused rightly, because they leave out something that the program needs. "
            "Now and then an unusual sentence will still be refused; the message then says which idea is missing.")


def sentence_words() -> str:
    """Tasks in which the learner writes a sentence of their own (a prompt, a tool's description, a commit message): how many good wordings pass."""
    tasks = [t for f in sorted((DATA / "words").glob("*.json")) for t in json.loads(f.read_text())["tasks"]]
    n = lambda k: sum(t.get(k, 0) or 0 for t in tasks)
    return (f"{len(tasks)} such tasks in {len({t['lab'] for t in tasks})} labs. {n('sensible_tried'):,} sensible sentences: {n('sensible_refused_before')} were refused before the repairs, {n('sensible_refused_after')} now. "
            f"{n('insufficient_tried')} sentences that leave out what the task asks for: {n('insufficient_accepted_before')} passed before, {n('insufficient_accepted_after')} now." + fresh_words()) if tasks else "not run yet"


def blind_words(b: dict) -> str:
    if not b["tasks"]:
        return "not run yet"
    said = Counter(x["world_class"] for x in b["labs"])
    return (f"{b['tasks']} tasks in {len(b['labs'])} labs. {b['right']} right answers: {b['passed']} accepted at once, {b['own_slip']} after a slip of the tester's own, "
            f"{b['unfair']} refused although {'it was' if b['unfair'] == 1 else 'they were'} right (repaired since). "
            f"{b['slips']} typical slips: {b['slips_seen']} refused, and {b['slips_led']} times the message led straight to the cause. "
            f"\"Is this lab world class?\" {', '.join(f'{k}: {said[k]}' for k in ('yes', 'almost', 'no') if said[k])}.")


def main(folder: str, first: str = "", last_page: str = "") -> None:
    s, verdicts = Path(folder), json.loads((DATA / "verdicts.json").read_text()) if (DATA / "verdicts.json").is_file() else {}
    titles, state, tests, size = {}, {}, {}, {}
    for _, labs in GROUPS:
        for lab in labs:
            y = yaml.safe_load((LABS / lab / "lab.yaml").read_text())
            titles[lab] = y["title"]
            tasks = sum(len(c.get("tasks") or []) for c in y["chapters"])
            size[lab] = (len(y["chapters"]), tasks)
            t = tests[lab] = results(lab, s)
            fix, two, v = load("fixes", lab), marks(load("learner2", lab)), verdicts.get(lab, {})
            if v.get("commands_seen") and "commands" in t:  # every remaining one was looked at: a failure the lesson shows on purpose
                t["commands_open"] = 0
            share, *_ = core(after_repair(lab) or load("syllabus", lab))
            kinds = Counter(x["kind"] for x in fix["fixed"]) if fix else {}
            fixed = [f"{n} {SAID[k][0 if n == 1 else 1]}" for k, n in sorted(kinds.items(), key=lambda i: (list(SAID).index(i[0]) if i[0] in SAID else 99)) if k in SAID]
            works = t.get("test_ok") and t.get("alone") == t.get("chapters") and (not two or two["high"] == 0 or v.get("high_repaired"))
            tone = v.get("tone") or ("no" if not works else "ok" if share >= 85 else "gaps")
            state[lab] = {
                "status": v.get("status") or {"ok": "Ready", "gaps": "Works; topics missing", "no": "Not ready"}[tone], "tone": tone,
                "size": f"{len(y['chapters'])} chapters, {tasks} tasks",
                "tasks": f"{t['tasks_passed']} of {t['tasks_tested']}" if t.get("tasks_tested") else "",
                "commands": f"{t['commands'] - t['commands_open']} of {t['commands']}" if "commands" in t else "",
                "versions": v.get("versions") or "; ".join(f"{x['what']} {x['to']}" for x in (fix or {}).get("versions", [])[:3]),
                "text": v.get("text") or ((load("learner2", lab) or load("learner", lab) or {}).get("why", "")), "fixed": [*v.get("fixed", []), *fixed], "left": v.get("left", [])}
    old = json.loads((DATA / "summary.json").read_text()) if (DATA / "summary.json").is_file() else {}
    old |= {"titles": titles, "state": state, "tests": tests, "numbers": {**numbers(tests, size, s, state), **verdicts.get("_words", {})}}
    old["date"] = "25 December 2026"
    old["first_page"] = Path(first).read_text() if first else old.get("first_page", "{{LAB_TABLE}}")
    old["last_page"] = Path(last_page).read_text() if last_page else old.get("last_page", "")
    (DATA / "summary.json").write_text(json.dumps(old, indent=1, ensure_ascii=False))
    print({k: sum(x["tone"] == k for x in state.values()) for k in ("ok", "gaps", "no")}, "labs;", sum(len((load("fixes", l) or {"fixed": []})["fixed"]) for l in titles), "repairs")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], *(a[a.index(k) + 1] if k in a else "" for k in ("--first", "--last")))
