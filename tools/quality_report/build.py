"""Builds the LabBox quality report (HTML) from the test results in data/, so every number in it comes from a file.

  python tools/quality_report/build.py "reports/LabBox quality report.html"

data/syllabus/<lab>.json   the comparison with the five best courses found on the internet
data/learner/<lab>.json    a first-time learner's report on the chapters they took (before the repairs)
data/learner2/<lab>.json   the same by another learner on other chapters, after the repairs
data/fixes/<lab>.json      what was repaired, what was not, and why
data/summary.json          totals of the automatic tests, spend, and the texts of the first page
"""
import html
import json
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
        rows.append(f"<tr class='group'><td colspan='8'>{e(group)}</td></tr>")
        details.append(f"<h3>{e(group)}</h3>")
        for lab in labs:
            syl, one, two, fix = load("syllabus", lab), marks(load("learner", lab)), marks(load("learner2", lab)), load("fixes", lab)
            state = s["state"].get(lab, {})
            share, missing, partly = core(syl)
            now = two or one
            status, tone = state.get("status", "not tested"), state.get("tone", "no")
            colour = {"ok": "green", "gaps": "amber", "no": "red"}[tone]
            rows.append(
                f"<tr><td><b>{e(titles[lab])}</b><br><span class='small'>{e(state.get('size', ''))}</span></td>"
                f"<td class='{pct_class(share)}'>{share:.0f}%</td>"
                f"<td>{one['theory']:.1f}{' &rarr; <b>%.1f</b>' % two['theory'] if two else ''}</td>"
                f"<td>{one['task']:.1f}{' &rarr; <b>%.1f</b>' % two['task'] if two else ''}</td>"
                f"<td>{e(state.get('tasks', ''))}</td><td>{e(state.get('commands', ''))}</td><td>{e(state.get('versions', ''))}</td>"
                f"<td class='{colour}'>{e(status)}</td></tr>")
            gaps = "".join(f"<li><b>{e(g['what'])}</b> <span class='small'>({e(g['size'])})</span></li>" for g in syl["gaps_to_fix"])
            best = ", ".join(f"{e(c['name'])} ({e(c['platform'])})" for c in syl["courses"])
            fixed = "".join(f"<li>{e(x)}</li>" for x in state.get("fixed", []))
            left = "".join(f"<li>{e(x)}</li>" for x in state.get("left", []))
            details.append(
                f"<div class='lab {tone}'><h3 style='margin-top:2px'>{e(titles[lab])}: <span class='{colour}'>{e(status)}</span></h3>"
                f"<p>{e(state.get('text', ''))}</p>"
                + (f"<p><b>Repaired tonight</b></p><ul>{fixed}</ul>" if fixed else "")
                + (f"<p><b>Still open</b></p><ul>{left}</ul>" if left else "")
                + f"<p><b>What the best courses teach and this one does not (your decision, nothing was added)</b></p><ul>{gaps}</ul>"
                f"<p class='small'>Compared with: {best}. Core topics covered: {share:.0f}%. "
                f"{len(fix['fixed']) if fix else 0} repairs in this lab.</p></div>")
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>LabBox quality report</title><style>{CSS}</style></head><body>"
            f"<h1>LabBox quality report</h1><p class='sub'>{e(s['date'])} · For Telusko management · Every lab, every chapter, every task</p>"
            + s["first_page"].replace("{{LAB_TABLE}}",
                                      "<table><tr><th>Lab</th><th>Topics of the best courses it teaches</th><th>Theory, out of 5</th><th>Tasks, out of 5</th>"
                                      "<th>Tasks that work</th><th>Lesson commands that work</th><th>Versions</th><th>Result</th></tr>" + "".join(rows) + "</table>")
            + "<h2>Lab by lab</h2>" + "".join(details) + s["last_page"] + "</body></html>")
    assert "\u2014" not in page, "em dash in the report"
    Path(out).write_text(page)
    print(f"{out}: {len(page) // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1])
