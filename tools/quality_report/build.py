"""Builds the LabBox quality report (HTML) from the test results in data/, so every number in it comes from a file.

  python tools/quality_report/build.py "reports/LabBox quality report.html"

data/syllabus/<lab>.json   the comparison with the five best courses found on the internet
data/learner/<lab>.json    a first-time learner's report on the chapters they took (before the repairs)
data/learner2/<lab>.json   the same by another learner on other chapters, after the repairs
data/learner3/<lab>.<job>.json   the same for every chapter that nobody had taken yet (third round)
data/answers/<lab>.json, <lab>-2.json    every task tried with many right and many wrong answers (fourth round; -2: the third round's chapters)
data/fixes/<lab>.json      what was repaired, what was not, and why
data/coverage/<lab>.json   the comparison made again after the repairs, by an agent that did not write them
data/summary.json          totals of the automatic tests, spend, and the texts of the first page (summarize.py fills it)
"""
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
WEIGHT = {"covered": 1.0, "partly": 0.5, "missing": 0.0}
GROUPS = [("AI labs", ["agent-from-scratch", "langchain", "langgraph", "rag-vector-databases", "agent-security", "evals-and-observability",
                       "forward-deployed-engineer", "spring-ai", "langchain4j", "mcp-servers", "mcp-production"]),
          ("Languages", ["python-basics", "java-basics", "javascript-basics", "go-basics", "rust-basics"]),
          ("Web and data", ["spring-boot-first-api", "fastapi-first-api", "express-api", "sql-from-zero", "redis-in-practice",
                            "postgres-transactions-and-locks", "rate-limiter"]),
          ("Tools and servers", ["git-without-fear", "linux-on-call", "docker-start-to-ship", "kubernetes-from-zero"])]


def load(kind: str, lab: str) -> dict | None:
    f = DATA / kind / f"{lab}.json"
    return json.loads(f.read_text()) if f.is_file() else None


def e(x) -> str:
    return html.escape(str(x), quote=False)


def core(s: dict) -> tuple[float, list[dict], list[dict]]:
    """Coverage of the core topics: those that at least half of the compared courses teach."""
    n = len(s["courses"])
    topics = [t for t in s["topics"] if len(t["taught_by"]) * 2 >= n and t["ours"] != "elsewhere"]
    share = 100 * sum(WEIGHT[t["ours"]] for t in topics) / len(topics)
    return share, [t for t in topics if t["ours"] == "missing"], [t for t in topics if t["ours"] == "partly"]


def after_repair(lab: str) -> dict | None:
    """The comparison with the best courses after the repairs: the same topics, judged again."""
    if not (a := load("coverage", lab)):
        return None
    syl, now = load("syllabus", lab), {t["topic"]: t["now"] for t in a["topics"]}
    return {**syl, "topics": [{**t, "ours": now.get(t["topic"], t["ours"])} for t in syl["topics"]]}


def open_gaps(lab: str) -> list[tuple[str, str]]:
    """What COURSE_GAPS.md still lists as missing for a lab (its ticked entries were added): (what, size)."""
    text = (HERE.parents[1] / "COURSE_GAPS.md").read_text()
    part = next((p for p in re.split(r"\n(?=### )", text) if f"(`{lab}`)" in p.split("\n")[0]), "")
    return re.findall(r"^- \[ \] \*\*(.+?)\*\* \((.+?)\)", part, re.M)


def marks(r: dict | None) -> dict | None:
    if not r:
        return None
    ch = r["chapters"]
    avg = lambda k: sum(c[k] for c in ch) / len(ch)
    sev = lambda s: sum(p["severity"] == s for c in ch for p in c["problems"])
    tasks = [t for c in ch for t in c.get("tasks", [])]
    return {"theory": (avg("clarity") + avg("depth") + avg("interest")) / 3, "clarity": avg("clarity"), "depth": avg("depth"), "interest": avg("interest"),
            "task": avg("task"), "high": sev("high"), "medium": sev("medium"), "low": sev("low"), "chapters": len(ch),
            "first": sum(bool(t.get("first_try")) for t in tasks), "tasks": len(tasks), "verdict": r["world_class"].split(".")[0].split(",")[0].strip().lower()}


def third(lab: str) -> dict:
    """The third round's learners took every chapter that was left: how many tasks went at the first try, what they found."""
    ch = [c for f in sorted((DATA / "learner3").glob(f"{lab}.*.json")) for c in json.loads(f.read_text())["chapters"]]
    tasks, problems = [t for c in ch for t in c.get("tasks", [])], [p for c in ch for p in c.get("problems", [])]
    return {"chapters": len(ch), "tasks": len(tasks), "first": sum(bool(t.get("first_try")) for t in tasks),
            **{s: sum(p.get("severity") == s for p in problems) for s in ("high", "medium", "low")}}


def answers(lab: str) -> dict:
    """Right answers that look different from ours, and wrong ones, tried against Check by the third and the fourth round:
    how many, and how many of them it judged wrongly before the repairs."""
    n = {"right": 0, "right_bad": 0, "wrong": 0, "wrong_bad": 0}
    for f in sorted((DATA / "learner3").glob(f"{lab}.*.json")):
        for c in json.loads(f.read_text())["chapters"]:
            for many, one, good, bad, ok in (("different_answers", "different_answer", "right", "right_bad", "accepted"),
                                             ("wrong_answers", "wrong_answer", "wrong", "wrong_bad", "refused")):
                tried = [x for x in (c.get(many) or [c.get(one)]) if isinstance(x, dict)]
                n[good] += len(tried)
                n[bad] += sum(not x.get(ok) for x in tried)
    for t in [t for name in (lab, *(f"{lab}-{n}" for n in range(2, 8))) for t in (load("answers", name) or {"tasks": []})["tasks"]]:
        n["right"] += t.get("right_tried", 0)
        n["right_bad"] += t.get("right_refused_before_repair", 0)
        n["wrong"] += t.get("wrong_tried", 0)
        n["wrong_bad"] += t.get("wrong_accepted_before_repair", 0)
    return n


def blind(lab: str = "") -> dict:
    """The last exam: people who had never seen the checks wrote two right answers and one slip for tasks drawn by lot, and gave their opinion."""
    files = [json.loads(f.read_text()) for f in sorted((DATA / "blind").glob("*.json"))]
    # A second look after the repairs of what they had missed: the newest opinion of a lab counts, its first complaint and praise stay.
    again = {x["lab"]: x for f in sorted((DATA / "blind" / "second").glob("*.json")) for x in json.loads(f.read_text())["labs"]}
    for d in files:
        for x in d.get("labs", []):
            if x["lab"] in again:
                x["first_answer"] = x["world_class"]
                x.update({k: again[x["lab"]][k] for k in ("world_class", "lesson_mark", "task_mark")})
    tasks = [t for d in files for t in d["tasks"] if lab in ("", t["lab"])]
    right = [a for t in tasks for a in t["right"]]
    slips = [t["slip"] for t in tasks if t.get("slip")]
    return {"tasks": len(tasks), "right": len(right), "passed": sum(bool(a["passed"]) and not a.get("verdict") for a in right), "own_slip": sum(a.get("verdict") == "my slip" for a in right),
            "unfair": sum(a.get("verdict") in ("unfair", "unclear text") for a in right), "slips": len(slips), "slips_seen": sum(bool(x["refused"]) for x in slips),
            "slips_led": sum(x.get("leads_to_cause") == "yes" for x in slips if x["refused"]),
            "labs": [x for d in files for x in d.get("labs", []) if lab in ("", x["lab"])]}


def pct_class(v: float) -> str:
    return "green" if v >= 85 else ("" if v >= 75 else "red")


CSS = """
body{font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1f2328;max-width:1100px;margin:32px auto;padding:0 24px;line-height:1.5;font-size:15px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:21px;margin:36px 0 8px;padding-top:12px;border-top:2px solid #d0d7de}
h3{font-size:17px;margin:22px 0 6px}.sub{color:#57606a;margin:0 0 20px}
table{border-collapse:collapse;width:100%;margin:10px 0 14px;font-size:14px}th,td{border:1px solid #d0d7de;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f6f8fa;font-weight:600}tr.group td{background:#f6f8fa;font-weight:600}
.red{color:#b3261e;font-weight:600}.green{color:#1a7f37;font-weight:600}.amber{color:#9a6700;font-weight:600}
.small{font-size:12.5px;color:#57606a;font-weight:400}
.box{border:2px solid #1f2328;border-radius:8px;padding:12px 18px;margin:16px 0;background:#fbfbfb}
.warn{border:2px solid #b3261e;border-radius:8px;padding:10px 16px;margin:14px 0;background:#fdf3f2}
.lab{border-left:5px solid #8c959f;padding:2px 0 2px 16px;margin:22px 0}
.lab.ok{border-left-color:#1a7f37}.lab.gaps{border-left-color:#bf8700}.lab.no{border-left-color:#b3261e}
ul{margin:4px 0 10px;padding-left:22px}li{margin:2px 0}
@media print{body{margin:0;max-width:none;font-size:12px}table{font-size:11px}h2,h3{break-after:avoid}tr,.box,.warn{break-inside:avoid}}
"""


def main(out: str) -> None:
    s = json.loads((DATA / "summary.json").read_text())
    titles = s["titles"]
    rows, details = [], []
    for group, labs in GROUPS:
        rows.append(f"<tr class='group'><td colspan='9'>{e(group)}</td></tr>")
        details.append(f"<h3>{e(group)}</h3>")
        for lab in labs:
            syl, one, two, fix = load("syllabus", lab), marks(load("learner", lab)), marks(load("learner2", lab)), load("fixes", lab)
            state, tried = s["state"].get(lab, {}), answers(lab)
            before, *_ = core(syl)
            share, missing, partly = core(again) if (again := after_repair(lab)) else core(syl)
            now = two or one
            exam = (blind(lab)["labs"] or [None])[0]  # the last tester's marks count as today's: round 2 was before most repairs
            theory, task = (exam["lesson_mark"], exam["task_mark"]) if exam else (two["theory"], two["task"]) if two else (None, None)
            status, tone = state.get("status", "not tested"), state.get("tone", "no")
            colour = {"ok": "green", "gaps": "amber", "no": "red"}[tone]
            rows.append(
                f"<tr><td><b>{e(titles[lab])}</b><br><span class='small'>{e(state.get('size', ''))}</span></td>"
                f"<td class='{pct_class(share)}'>{f'{before:.0f}% &rarr; ' if again else ''}{share:.0f}%</td>"
                f"<td>{one['theory']:.1f}{f' &rarr; <b>{theory:.1f}</b>' if theory else ''}</td>"
                f"<td>{one['task']:.1f}{f' &rarr; <b>{task:.1f}</b>' if task else ''}</td>"
                f"<td>{e(state.get('tasks', ''))}</td><td>{f'{tried["right"]} + {tried["wrong"]}' if tried['right'] else ''}</td><td>{e(state.get('commands', ''))}</td><td>{e(state.get('versions', ''))}</td>"
                f"<td class='{colour}'>{e(status)}</td></tr>")
            gaps = "".join(f"<li><b>{e(what)}</b> <span class='small'>({e(how)})</span></li>" for what, how in open_gaps(lab))
            best = ", ".join(f"{e(c['name'])} ({e(c['platform'])})" for c in syl["courses"])
            fixed = "".join(f"<li>{e(x)}</li>" for x in state.get("fixed", []))
            left = "".join(f"<li>{e(x)}</li>" for x in state.get("left", []))
            last = "".join(f"<p><b>A last tester, who knew neither the lab nor its checks:</b> lessons {x['lesson_mark']:.1f}, tasks {x['task_mark']:.1f} out of 5. World class: "
                           f"<b>{e(x['world_class'])}</b>. {e(x['praise'])} {e(x.get('answer') or x['complaint'])}</p>" for x in blind(lab)["labs"])
            details.append(
                f"<div class='lab {tone}'><h3 style='margin-top:2px'>{e(titles[lab])}: <span class='{colour}'>{e(status)}</span></h3>"
                f"<p>{e(state.get('text', ''))}</p>{last}"
                + (f"<p><b>Repaired tonight</b></p><ul>{fixed}</ul>" if fixed else "")
                + (f"<p><b>Still open</b></p><ul>{left}</ul>" if left else "")
                + f"{f'<p><b>What the best courses teach and this one does not yet (your decision)</b></p><ul>{gaps}</ul>' if gaps else ''}"
                f"<p class='small'>Compared with: {best}. Core topics covered: {share:.0f}%. "
                f"{len(fix['fixed']) if fix else 0} repairs in this lab.</p></div>")
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>LabBox quality report</title><style>{CSS}</style></head><body>"
            f"<h1>LabBox quality report</h1><p class='sub'>{e(s['date'])} · For Telusko management · Every lab, every chapter, every task</p>"
            + s["first_page"].replace("{{LAB_TABLE}}",
                                      "<table><tr><th>Lab</th><th>Topics of the best courses it teaches</th><th>Theory, out of 5</th><th>Tasks, out of 5</th>"
                                      "<th>Tasks that work</th><th>Other right answers + wrong answers tried</th><th>Lesson commands that work</th><th>Versions</th><th>Result</th></tr>" + "".join(rows) + "</table>")
            + "<h2>Lab by lab</h2>" + "".join(details) + s["last_page"] + "</body></html>")
    sizes = [how for labs in GROUPS for lab in labs[1] for _, how in open_gaps(lab)]
    chapters, several, steps = (sum(how == k for how in sizes) for k in ("a chapter", "several chapters", "a step"))
    words = {**s.get("numbers", {}), "CHAPTERS_OPEN": f"{chapters} chapters, {several} subjects that need several chapters, and {steps} smaller steps"}
    for _ in range(2):  # a text of its own may hold a number too
        page = re.sub(r"\{\{(\w+)\}\}", lambda m: str(words.get(m[1], m[0])), page)
    if left := sorted(set(re.findall(r"\{\{\w+\}\}", page))):
        print("no value yet for", ", ".join(left))
    assert "\u2014" not in page, "em dash in the report"
    Path(out).write_text(page)
    print(f"{out}: {len(page) // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1])
