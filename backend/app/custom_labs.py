"""Custom labs (owner, 9 December 2026): a Pro learner answers detailed questions, LabBox asks a few follow-ups, then a
model writes a private lab just for them, checked on a real machine like every other lab.

Who and how much: Pro learners (and admins), CUSTOM_LAB_MONTHLY (2) a calendar month in India time; failed builds do not
count. Spend: the model is CUSTOM_LAB_MODEL (gpt-6.1-terra, about 3 cents a lab), every call is recorded in
llm_request (endpoint custom_lab, the Admin OpenAI tab shows it as "Custom labs"), and no new build starts once today's
custom-lab spend reaches CUSTOM_LAB_DAILY_USD.

How a lab is made (the challenges generator's pattern, so the result is always well formed):
1. The learner's answers (and the follow-up answers) go to the model, which returns a JSON spec: title, a running
   project, 3 to 5 chapters, each with a story, a concept, a guess-first question, one or two function tasks (file,
   function, starter, solution, at least four test cases, three hints) and a recap.
2. LabBox renders the lab from the spec: lab.yaml, the lessons in LabBox's step format, starter and solution files, and
   one check script per chapter from a fixed template (Python or JavaScript) that prints @@RESULT lines.
3. It checks the lab like `labbox test-lab`: the starter must fail every task and the solution must pass every task, on
   the language's base image. Failures go back to the model to fix, up to CUSTOM_LAB_FIX_ROUNDS times.
4. The finished lab lives in CUSTOM_LABS_DIR/<id>/, is private to its owner (other accounts get 404), never listed, and
   loads on demand in any backend process.

Tests use CUSTOM_LAB_PROVIDER=fake: a canned spec, no OpenAI."""
import json
import logging
import re
import shutil
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import yaml
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, func, select

from .config import get_settings
from .db import engine
from .llm_gateway import NEW_OPENAI, fit_model
from .models import CustomLab, LlmRequest, User, utcnow

log = logging.getLogger("labbox.custom_labs")
IST = ZoneInfo("Asia/Kolkata")
PREFIX = "custom-"

LANGS = {
    "python": {"label": "Python", "image": "labbox/python:v2", "ext": ".py", "packages": ["pypi"]},
    "javascript": {"label": "JavaScript (Node.js)", "image": "labbox/node:v2", "ext": ".js", "packages": ["npm"]},
}
LEVELS = {"new": "new to this topic", "some": "has tried it a little", "comfortable": "comfortable, wants depth"}
GOALS = {"job": "preparing for a job or interviews", "work": "needs it for work now", "project": "building a project",
         "curious": "curious, learning for fun"}


# ---------- the interview

class Answers(BaseModel):
    topic: str = Field(min_length=3, max_length=300)      # what they want to learn or practise
    goal: str = "curious"                                  # GOALS
    goal_detail: str = Field(default="", max_length=400)
    level: str = "some"                                    # LEVELS
    language: str = "python"                               # LANGS
    project: str = Field(default="", max_length=400)       # a project or domain they care about
    known: str = Field(default="", max_length=400)         # what they already know well
    chapters: int = Field(default=4, ge=3, le=5)
    avoid: str = Field(default="", max_length=400)         # anything to include or avoid


class FollowUp(BaseModel):
    question: str
    answer: str = ""


def _brief(a: Answers, followups: list[FollowUp]) -> str:
    lines = [
        f"Topic to learn or practise: {a.topic}",
        f"Goal: {GOALS.get(a.goal, a.goal)}. {a.goal_detail}".strip(),
        f"Level in this topic: {LEVELS.get(a.level, a.level)}",
        f"Language: {LANGS[a.language]['label']}",
        f"A project or domain they care about: {a.project or 'none given: pick a distinctive, practical one'}",
        f"Already knows well: {a.known or 'not said'}",
        f"Chapters: {a.chapters} (about 15 minutes each)",
        f"Include or avoid: {a.avoid or 'nothing said'}",
    ]
    lines += [f"Follow-up: {f.question} Answer: {f.answer or '(skipped)'}" for f in followups]
    return "\n".join(lines)


def validate_answers(a: Answers) -> Answers:
    if a.language not in LANGS:
        raise HTTPException(400, "Choose Python or JavaScript.")
    if a.level not in LEVELS or a.goal not in GOALS:
        raise HTTPException(400, "Choose a level and a goal from the list.")
    return a


# ---------- quota, spend and access

def month_start(now: datetime | None = None) -> datetime:
    d = (now or utcnow()).replace(tzinfo=timezone.utc).astimezone(IST)
    return d.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).replace(tzinfo=None)


def used_this_month(session: Session, user_id: int) -> int:
    return int(session.exec(select(func.count()).select_from(CustomLab).where(
        CustomLab.user_id == user_id, CustomLab.created_at >= month_start(),
        col(CustomLab.status).in_(["queued", "generating", "testing", "ready"]))).one())


def spend_today(session: Session) -> float:
    d = utcnow().replace(tzinfo=timezone.utc).astimezone(IST)
    start = d.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).replace(tzinfo=None)
    return float(session.exec(select(func.coalesce(func.sum(LlmRequest.cost_usd), 0.0)).where(
        LlmRequest.endpoint == "custom_lab", LlmRequest.created_at >= start)).one())


def require_allowed(session: Session, user: User) -> None:
    from . import billing

    if not billing.is_pro(user):
        raise HTTPException(402, {"code": billing.PRO_REQUIRED, "message": "Custom labs are part of LabBox Pro."})
    s = get_settings()
    if not user.is_admin and used_this_month(session, user.id) >= s.CUSTOM_LAB_MONTHLY:
        raise HTTPException(429, f"You have built {s.CUSTOM_LAB_MONTHLY} custom labs this month. The count starts again on the 1st.")
    if spend_today(session) >= s.CUSTOM_LAB_DAILY_USD:
        raise HTTPException(503, "Custom labs are resting for today (the daily budget is used). Try again tomorrow.")


def lab_id_for(user_id: int, n: int) -> str:
    return f"{PREFIX}u{user_id}-{n}"


def owner_of(lab_id: str) -> int | None:
    m = re.match(rf"^{PREFIX}u(\d+)-\d+$", lab_id)
    return int(m.group(1)) if m else None


def labs_dir() -> Path:
    d = get_settings().CUSTOM_LABS_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------- the model

SYSTEM = """You design short, hands-on coding labs for LabBox, where each lesson runs beside a real editor and terminal and
every task is checked by real tests. Write for one learner, from their answers. Plain, calm, precise English for
readers whose first language may not be English; explain every new term at first use; few analogies. Never use em
dashes. Never use tea, chai, coffee or any drink as an example. Invent a distinctive running project with a plain
English name for what it does (not a person's name), and build it up chapter by chapter.

Return only JSON with this shape:
{"title": str (max 60 chars), "subtitle": str (one line, what they build), "project": {"name": str, "what": str},
 "chapters": [ {"title": str, "story": str (2-4 sentences: the project's situation that needs this chapter),
   "concept": str (markdown, 180 to 320 words: why this matters in the project, then the idea explained step by step,
      every new term defined at first use, then a worked example in a fenced code block that uses DIFFERENT data and a
      DIFFERENT function from the task, so it teaches without giving the task's answer away, then one line on a common
      mistake),
   "predict": {"question": str, "options": [str, str, str], "answer": 0|1|2, "explain": str},
   "tasks": [ {"id": snake_case unique across the lab, "title": str, "file": str (a file name like parcels.py or
      parcels.js), "func": str (the function name), "instructions": str (what to write, with one example call and its
      result), "starter": str (the whole file: the function with a TODO comment `TODO (task <id>)` and a wrong
      placeholder return), "solution": str (the whole file, correct), "cases": [[args, expected], ...] (4 to 7 cases;
      args is the argument list as source code without brackets, expected is a literal, both valid in the lab's
      language; include edge cases), "hints": [str, str, str] (each more specific, never the solution's code)} ]
      (1 or 2 tasks),
   "recap": [str, str, str] } ] }
Never put the task's solution, or code that differs from it only by names, anywhere in the story, concept, predict,
instructions or hints. Functions take plain values (numbers, strings, lists, dicts or objects) and return plain values; no input(), no
printing, no files, no network, no randomness, no time. JavaScript files use `export function`. Python files are
standalone modules. The starter must fail every case; the solution must pass every case."""

FOLLOWUP_SYSTEM = """You help design a personal coding lab. From the learner's answers, ask exactly three short follow-up
questions that would most change what the lab should teach or build (for example the depth they want, a concrete
situation from their work, which parts they find hard). One sentence each, no em dashes. Return only JSON:
{"questions": [str, str, str]}"""


class Usage(BaseModel):
    prompt: int = 0
    completion: int = 0


def _price(u: Usage) -> float:
    s = get_settings()
    return u.prompt / 1e6 * s.CUSTOM_LAB_PRICE_IN + u.completion / 1e6 * s.CUSTOM_LAB_PRICE_OUT


def _record(user_id: int, lab_id: str, u: Usage, latency_ms: int, status: int = 200, error: str | None = None) -> None:
    with Session(engine) as session:
        session.add(LlmRequest(user_id=user_id, lab_id=lab_id, endpoint="custom_lab", alias="custom-lab",
                               model=f"openai/{get_settings().CUSTOM_LAB_MODEL}", prompt_tokens=u.prompt,
                               completion_tokens=u.completion, cost_usd=round(_price(u), 6), latency_ms=latency_ms,
                               status=status, error=error))
        session.commit()


def call_model(user_id: int, lab_id: str, system: str, user_text: str, max_tokens: int = 12000) -> dict:
    """One JSON answer from the model; recorded with its cost. CUSTOM_LAB_PROVIDER=fake answers from fake_spec()."""
    s = get_settings()
    if s.CUSTOM_LAB_PROVIDER == "fake":
        _record(user_id, lab_id, Usage(prompt=1000, completion=500), 1)
        return {"questions": ["Which part feels hardest?", "Where will you use this?", "How deep should it go?"]} \
            if system is FOLLOWUP_SYSTEM else fake_spec(user_text)
    if not s.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set")
    body = {"model": s.CUSTOM_LAB_MODEL, "response_format": {"type": "json_object"}, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_text}]}
    if NEW_OPENAI.match(s.CUSTOM_LAB_MODEL) and s.CUSTOM_LAB_REASONING != "none":
        # The model thinks before it writes (expected values come out right more often); its thinking counts as output.
        body |= {"reasoning_effort": s.CUSTOM_LAB_REASONING, "max_tokens": max_tokens * 3}
    else:
        body["temperature"] = 0.4
    started = time.monotonic()
    try:
        r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=600,
                       headers={"Authorization": f"Bearer {s.OPENAI_API_KEY}"}, json=fit_model("openai", s.CUSTOM_LAB_MODEL, body))
    except httpx.HTTPError as e:
        _record(user_id, lab_id, Usage(), int((time.monotonic() - started) * 1000), 502, type(e).__name__)
        raise RuntimeError(f"The model could not be reached ({type(e).__name__})") from e
    ms = int((time.monotonic() - started) * 1000)
    if r.status_code >= 400:
        _record(user_id, lab_id, Usage(), ms, r.status_code, r.text[:300])
        from . import ai_resting
        if ai_resting.kind_of(r.status_code, r.text) == "resting":
            ai_resting.mark()
        raise RuntimeError(f"The model refused ({r.status_code})")
    body = r.json()
    u = body.get("usage") or {}
    _record(user_id, lab_id, Usage(prompt=u.get("prompt_tokens", 0), completion=u.get("completion_tokens", 0)), ms)
    return json.loads(body["choices"][0]["message"]["content"])


def moderate(text: str) -> None:
    """OpenAI's moderation endpoint (free) on the learner's answers; flagged text is refused."""
    s = get_settings()
    if s.CUSTOM_LAB_PROVIDER == "fake" or not s.OPENAI_API_KEY:
        return
    try:
        r = httpx.post("https://api.openai.com/v1/moderations", timeout=30, headers={"Authorization": f"Bearer {s.OPENAI_API_KEY}"},
                       json={"model": "omni-moderation-latest", "input": text[:8000]})
        if r.status_code < 400 and any(x.get("flagged") for x in r.json().get("results", [])):
            raise HTTPException(400, "Those answers cannot be used for a lab. Please describe a coding topic.")
    except httpx.HTTPError:
        log.warning("moderation unreachable; continuing")


# ---------- rendering a spec into a lab folder

def _slug(s: str, n: int = 28) -> str:
    """A folder name from a title, cut at a whole word."""
    words, out = re.sub(r"[^a-z0-9]+", " ", s.lower()).split(), ""
    for w in words:
        if len(out) + len(w) + (1 if out else 0) > n:
            break
        out = f"{out}-{w}" if out else w
    return out or (words[0][:n] if words else "chapter")


def _id(s: str) -> str:
    out = re.sub(r"[^a-z0-9_]", "_", s.lower()).strip("_")
    return out if re.match(r"^[a-z]", out) else f"t_{out}"


PY_CHECK = '''"""Check for {task}. Prints one @@RESULT line; never prints the solution."""
import importlib.util, json, math, sys, traceback
sys.dont_write_bytecode = True

def report(passed, message, expected=None, actual=None):
    r = {{"task": {task!r}, "passed": passed, "message": message}}
    if expected is not None:
        r["expected"], r["actual"] = expected, actual
    print("@@RESULT " + json.dumps(r), flush=True)

def same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(a, (list, tuple)) and type(a) is type(b):
        return len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b

def main():
    spec = importlib.util.spec_from_file_location({mod!r}, "/check/workspace/{folder}/{file}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fn = getattr(mod, {func!r}, None)
    if fn is None:
        return report(False, "{file} has no function {func}.")
    env = {{{func!r}: fn}}
    for args, want_src in {cases!r}:
        want = eval(want_src)
        got = eval(f"{func}({{args}})", env)
        if not same(got, want):
            return report(False, f"`{func}({{args}})` returned something else.", repr(want), repr(got))
    report(True, "Every case passes.")

try:
    main()
except Exception as e:
    traceback.print_exc()
    report(False, f"{file} raised {{type(e).__name__}}: {{e}}")
'''

JS_CHECK = '''// Check for {task}. Prints one @@RESULT line; never prints the solution.
const report = (passed, message, expected, actual) => {{
  const r = {{ task: {task_js}, passed, message }};
  if (expected !== undefined) {{ r.expected = expected; r.actual = actual; }}
  console.log("@@RESULT " + JSON.stringify(r));
}};
try {{
  const mod = await import("/check/workspace/{folder}/{file}");
  const fn = mod[{func_js}];
  if (typeof fn !== "function") {{ report(false, "{file} has no exported function {func}."); process.exit(0); }}
  const near = (a, b) => a === b || Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
  const same = (a, b) => {{
    if (typeof a === "number" && typeof b === "number") return near(a, b) || (Number.isNaN(a) && Number.isNaN(b));
    if (!a || !b || typeof a !== "object" || typeof b !== "object" || Array.isArray(a) !== Array.isArray(b)) return a === b;
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length && keys.every((k) => k in b && same(a[k], b[k]));
  }};
  for (const [args, wantSrc] of {cases_js}) {{
    const want = eval("(" + wantSrc + ")");
    const got = eval("fn(" + args + ")");
    if (!same(got, want)) {{ report(false, "`{func}(" + args + ")` returned something else.", JSON.stringify(want), JSON.stringify(got)); process.exit(0); }}
  }}
  report(true, "Every case passes.");
}} catch (e) {{
  report(false, "{file} threw " + (e && e.name) + ": " + (e && e.message));
}}
'''

RUN_CHECKS = '''#!/usr/bin/env bash
# One check per task; LABBOX_CHAPTER (set by LabBox) runs only that chapter's.
cd /check/workspace
for d in /check/tests/*/; do
  ch="$(basename "$d")"
  if [ -n "${LABBOX_CHAPTER:-}" ] && [ "$ch" != "$LABBOX_CHAPTER" ]; then continue; fi
  for f in "$d"check_*; do
    [ -f "$f" ] || continue
    case "$f" in *.py) python3 "$f" ;; *.mjs) node "$f" ;; esac
  done
done
'''


def _chapter_md(ch: dict, folder: str, lang: str) -> str:
    opts = "\n".join(f"- [{'x' if i == ch['predict']['answer'] else ' '}] {o}" for i, o in enumerate(ch["predict"]["options"]))
    parts = [
        f':::step{{type=story title="{_q(ch["title"])}"}}\n{ch["story"].strip()}\n:::',
        f':::step{{type=concept title="The idea"}}\n{ch["concept"].strip()}\n:::',
        f':::step{{type=predict title="Guess first"}}\n:::question\n{ch["predict"]["question"].strip()}\n:::\n{opts}\n:::explain\n'
        f'{ch["predict"]["explain"].strip()}\n:::\n:::',
    ]
    for t in ch["tasks"]:
        args = str(t["cases"][0][0])
        if lang == "python":
            code = f"from {Path(t['file']).stem} import {t['func']}; print({t['func']}({args}))"
            cmd = f"cd /workspace/{folder} && python3 -c '" + code.replace("'", "'\"'\"'") + "'"
        else:
            code = f"import {{ {t['func']} }} from './{t['file']}'; console.log({t['func']}({args}))"
            cmd = f"cd /workspace/{folder} && node --input-type=module -e '" + code.replace("'", "'\"'\"'") + "'"
        parts.append(f':::step{{type=try title="Try it as you go"}}\nRun your function on an example in the terminal while you work '
                     f'(the check tries more cases):\n\n```bash run\n{cmd}\n```\n:::')
        parts.append(f':::step{{type=task task={t["id"]} title="{_q(t["title"])}" file="{folder}/{t["file"]}" line="1"}}\n'
                     f'{t["instructions"].strip()}\n:::')
    parts.append(":::step{type=recap}\n" + "\n".join(f"- {r.strip()}" for r in ch["recap"]) + "\n:::")
    return "\n\n".join(parts) + "\n"


def _q(s: str) -> str:
    return s.replace('"', "'").replace("\n", " ").strip()


def render(spec: dict, lab_id: str, language: str, owner: int, dest: Path) -> None:
    """Write the lab folder from a spec (raises ValueError on a malformed spec)."""
    lang = LANGS[language]
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "chapters").mkdir(parents=True)
    (dest / "tests").mkdir()
    seen: set[str] = set()
    chapters = []
    for i, ch in enumerate(spec["chapters"], 1):
        cid = f"{i:02d}-{_slug(ch['title'])}"
        folder = cid
        tasks = []
        for t in ch["tasks"]:
            t["id"] = _id(t["id"])
            if t["id"] in seen:
                t["id"] = f"{t['id']}_{i}"
            seen.add(t["id"])
            if not t["file"].endswith(lang["ext"]):
                t["file"] = Path(t["file"]).stem + lang["ext"]
            if len(t["cases"]) < 3:
                raise ValueError(f"task {t['id']} has fewer than 3 cases")
            for side in ("starter", "solution"):
                f = dest / side / folder / t["file"]
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(t[side].rstrip() + "\n", encoding="utf-8")
            tdir = dest / "tests" / cid
            tdir.mkdir(exist_ok=True)
            cases = [[str(a), str(e)] for a, e in t["cases"]]
            if language == "python":
                (tdir / f"check_{t['id']}.py").write_text(PY_CHECK.format(task=t["id"], mod=Path(t["file"]).stem, folder=folder,
                                                                          file=t["file"], func=t["func"], cases=cases))
            else:
                (tdir / f"check_{t["id"]}.mjs").write_text(JS_CHECK.format(task=t["id"], task_js=json.dumps(t["id"]), folder=folder, file=t["file"],
                                                                           func=t["func"], func_js=json.dumps(t["func"]), cases_js=json.dumps(cases)))
            tasks.append({"id": t["id"], "title": t["title"][:120], "xp": 20, "hints": [h[:300] for h in t["hints"][:3]]})
        (dest / "chapters" / f"{cid}.md").write_text(_chapter_md(ch, folder, language), encoding="utf-8")
        chapters.append({"id": cid, "title": ch["title"][:80], "file": f"chapters/{cid}.md", "minutes": 15, "tasks": tasks})
    (dest / "tests" / "run_checks.sh").write_text(RUN_CHECKS)
    lab = {
        "id": lab_id, "version": 2, "title": spec["title"][:60], "subtitle": spec.get("subtitle", "")[:140],
        "description": f"A custom lab: {spec.get('project', {}).get('what', '')}"[:300], "language": language,
        "track": "languages", "tags": [language, "custom"], "level": "intermediate",
        "estimated_minutes": 15 * len(chapters), "listed": False, "reveal": "all", "ide": False,
        "image": lang["image"], "resources": "s", "owner_user_id": owner,
        "workspace": {"mount_path": "/workspace", "shell": "/bin/bash", "network": "lab", "packages": lang["packages"]},
        "check": {"command": ["bash", "/check/tests/run_checks.sh"], "timeout_seconds": 30, "network": "none"},
        "chapters": chapters,
    }
    (dest / "lab.yaml").write_text(yaml.safe_dump(lab, sort_keys=False, allow_unicode=True), encoding="utf-8")


def test_lab(dest: Path) -> list[str]:
    """Like `labbox test-lab`: the starter must fail every task, the solution pass every task. Returns the problems."""
    from . import checker
    from .labs import load_lab

    lab = load_lab(dest)
    get_settings().CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    problems = []
    for ch in lab.chapters:
        for label, src, want in (("starter", lab.starter_dir, False), ("solution", dest / "solution", True)):
            res = checker.check_folder(lab, ch.id, src, user_id=0)
            got = {r.task: r for r in res.results}
            for t in ch.tasks:
                r = got.get(t.id)
                if r is None or r.passed != want:
                    msg = r.message if r else "no result"
                    detail = f" (expected {r.expected}, got {r.actual})" if r and r.expected is not None else ""
                    problems.append(f"chapter {ch.id}, task {t.id}: the {label} should {'pass' if want else 'fail'} but "
                                    f"{'passed' if r and r.passed else 'failed'}: {msg}{detail}")
    return problems


# ---------- the build, in a background thread

_running: set[int] = set()
_lock = threading.Lock()


def _set(cid: int, **kw) -> None:
    with Session(engine) as session:
        row = session.get(CustomLab, cid)
        if row is None:
            return
        for k, v in kw.items():
            setattr(row, k, v)
        row.updated_at = utcnow()
        session.add(row)
        session.commit()


def build(cid: int) -> None:
    with Session(engine) as session:
        row = session.get(CustomLab, cid)
        if row is None:
            return
        answers = Answers(**json.loads(row.answers_json))
        followups = [FollowUp(**f) for f in json.loads(row.followups_json or "[]")]
        user_id, lab_id = row.user_id, row.lab_id
    s = get_settings()
    dest = labs_dir() / lab_id
    brief = _brief(answers, followups)
    try:
        _set(cid, status="generating", progress="Writing the lessons and tasks")
        spec = call_model(user_id, lab_id, SYSTEM, f"The learner's answers:\n{brief}\n\nWrite the lab spec.")
        problems: list[str] = []
        for round_no in range(s.CUSTOM_LAB_FIX_ROUNDS + 1):
            render(spec, lab_id, answers.language, user_id, dest)
            _set(cid, status="testing", progress=f"Checking every task on a real machine (round {round_no + 1})", title=spec["title"][:60])
            problems = test_lab(dest)
            if not problems:
                break
            if round_no == s.CUSTOM_LAB_FIX_ROUNDS:
                break
            _set(cid, status="generating", progress="Fixing what the checks found")
            spec = call_model(user_id, lab_id, SYSTEM, f"The learner's answers:\n{brief}\n\nYour spec:\n{json.dumps(spec)}\n\n"
                              f"Running it on a real machine found these problems:\n- " + "\n- ".join(problems[:12]) +
                              "\n\nReturn the whole corrected spec.")
        if problems:
            raise RuntimeError("The generated checks did not settle: " + "; ".join(problems[:3]))
        _set(cid, status="ready", progress="Ready", ready_at=utcnow(), error=None)
        forget(lab_id)
        log.info("custom lab %s ready for user %s", lab_id, user_id)
    except Exception as e:  # noqa: BLE001 the learner sees a calm message; the log keeps the detail
        log.exception("custom lab %s failed", lab_id)
        _set(cid, status="failed", progress="", error=str(e)[:500])
        shutil.rmtree(dest, ignore_errors=True)
    finally:
        with _lock:
            _running.discard(cid)


def start(cid: int) -> None:
    with _lock:
        if cid in _running:
            return
        _running.add(cid)
    if get_settings().CUSTOM_LAB_INLINE:
        build(cid)
    else:
        threading.Thread(target=build, args=(cid,), name=f"custom-lab-{cid}", daemon=True).start()


def recover() -> None:
    """At startup: builds that were running when the backend stopped are marked failed (they do not count)."""
    with Session(engine) as session:
        stale = session.exec(select(CustomLab).where(col(CustomLab.status).in_(["queued", "generating", "testing"]),
                                                     CustomLab.updated_at < utcnow() - timedelta(minutes=30))).all()
        for row in stale:
            row.status, row.error = "failed", "The build stopped when the server restarted. Try again; it does not count."
            session.add(row)
        session.commit()


# ---------- loading on demand

_cache: dict[str, tuple[float, object]] = {}


def forget(lab_id: str) -> None:
    _cache.pop(lab_id, None)


def load(lab_id: str):
    """The LabConfig of a finished custom lab, or None (loaded from disk, cached by the folder's time)."""
    from .labs import LabError, load_lab

    folder = labs_dir() / lab_id
    yaml_file = folder / "lab.yaml"
    if not yaml_file.is_file():
        return None
    mtime = yaml_file.stat().st_mtime
    hit = _cache.get(lab_id)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        lab = load_lab(folder)
    except LabError:
        log.exception("custom lab %s does not load", lab_id)
        return None
    _cache[lab_id] = (mtime, lab)
    return lab


# ---------- a canned spec for tests

def fake_spec(_: str) -> dict:
    return {
        "title": "Shelf counts", "subtitle": "Count and price a shop's stock", "project": {"name": "Shelfcount", "what": "a stock counter"},
        "chapters": [
            {"title": f"Chapter {n}", "story": "The stock list needs a total.", "concept": "Add numbers with a loop.\n\n```python\nprint(1 + 2)\n```",
             "predict": {"question": "What is 2 + 2?", "options": ["4", "22", "5"], "answer": 0, "explain": "Addition."},
             "tasks": [{"id": f"total_{n}", "title": f"Total {n}", "file": f"total{n}.py", "func": "total",
                        "instructions": "Write total(nums): the sum. total([1, 2]) returns 3.",
                        "starter": "def total(nums):\n    # TODO (task total_%d): the sum\n    return -1\n" % n,
                        "solution": "def total(nums):\n    return sum(nums)\n",
                        "cases": [["[1, 2]", "3"], ["[]", "0"], ["[5]", "5"], ["[-1, 1]", "0"]],
                        "hints": ["Start at 0.", "Add each number.", "Return the running total."]}],
             "recap": ["Loops add up.", "Start at zero.", "Return the total."]}
            for n in (1, 2, 3)
        ],
    }
