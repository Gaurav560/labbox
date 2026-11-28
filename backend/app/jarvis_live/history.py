"""Everything that happened in LabBox, for Jarvis (owner, 29 November: "give him all my context ... Jarvis should feel like
a personal assistant who knows everything happening in LabBox"; step 2 of "Jarvis knows LabBox").

Read from what LabBox already records, nothing new is collected: lesson steps visited (analytics_event "step"), every
Check and its results (check_run), tasks passed and hints used (task_progress), chapters started and completed
(chapter_progress), predictions (predict_answer), daily drills (drill_answer), design answers (design_answer),
certificates, and tutor questions (llm_request, counts only: the tutor's words are not stored).

- today(): one line for the start of every conversation ("Today so far: ...").
- activity(): the recent timeline, day by day in the learner's time zone (tool get_activity).
- lab_history(): one lab, chapter by chapter: time spent, tasks passed and not yet, how often each failed and why, hints,
  predictions (tool get_lab_history).
Time spent is worked out from the moments they did something: gaps up to ACTIVE_GAP count in full, longer ones as one
minute (they had stepped away).
"""
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select

from .. import jarvis
from ..models import (AnalyticsEvent, ChapterProgress, CheckRun, Certificate, DesignAnswer, DrillAnswer, LlmRequest,
                      PredictAnswer, TaskProgress, User, utcnow)

ACTIVE_GAP = timedelta(minutes=10)
MAX_CHARS = 12_000

TOOLS = [
    {"type": "function", "name": "get_activity",
     "description": ("What the learner did on LabBox recently, day by day in their time zone: the lessons they read and "
                     "for how long, every Check with what failed and why, chapters completed, predictions, daily drills, "
                     "tutor questions, certificates. Use it for 'what did I do yesterday', 'how was my week', 'where did "
                     "I get stuck', or to recall their recent work before suggesting what is next."),
     "parameters": {"type": "object", "properties": {
         "days": {"type": "integer", "description": ("How many days, counting today, 2 to 30 (default 7). Each day is "
                                                      "labelled (Today, Yesterday, then the weekday), so 2 covers "
                                                      "'yesterday' and 'today'.")}}}},
    {"type": "function", "name": "get_lab_history",
     "description": ("One lab's full story for this learner, chapter by chapter: done or where they are, time spent, "
                     "each task passed (and when) or not yet (how many Checks failed and the last reason), hints used, "
                     "predictions right first time. Use it for questions about a lab's progress or a past struggle."),
     "parameters": {"type": "object", "properties": {
         "lab": {"type": "string", "description": "The lab's name or id; leave out for the lab they are in or used last."}}}},
]
NAMES = {t["name"] for t in TOOLS}


# ------------------------------------------------------------------ helpers

def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _local(dt: datetime, zone: ZoneInfo) -> datetime:
    return _utc(dt).astimezone(zone)


def _minutes(moments: list[datetime]) -> int:
    """Active minutes from the moments they did something."""
    total = timedelta()
    ordered = sorted(_utc(m) for m in moments)
    for a, b in zip(ordered, ordered[1:]):
        total += (b - a) if b - a <= ACTIVE_GAP else timedelta(minutes=1)
    return round(total.total_seconds() / 60) + (1 if ordered else 0)


def _lab_title(lab_id: str) -> str:
    lab = jarvis._safe_lab(lab_id)
    return lab.title if lab else lab_id


def _chapter(lab_id: str, chapter_id: str | None) -> str:
    lab = jarvis._safe_lab(lab_id)
    if not lab or not chapter_id:
        return chapter_id or ""
    ch = next((c for c in lab.chapters if c.id == chapter_id), None)
    return f"chapter {jarvis._chapter_number(lab, chapter_id)} \"{ch.title}\"" if ch else chapter_id


def _task_titles(lab_id: str) -> dict[str, str]:
    lab = jarvis._safe_lab(lab_id)
    return {t.id: t.title for c in lab.chapters for t in c.tasks} if lab else {}


def _duration(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d} min"


def _day_name(day, today) -> str:
    if day == today:
        return f"Today ({day:%a %d %b})"
    if day == today - timedelta(days=1):
        return f"Yesterday ({day:%a %d %b})"
    return f"{day:%A %d %b}"


def _cut(text: str) -> str:
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + "\n... (older entries left out)"


def _rows(session: Session, model, user_id: int, since: datetime, limit: int = 2000):
    return session.exec(select(model).where(model.user_id == user_id, model.created_at >= since)
                        .order_by(col(model.created_at)).limit(limit)).all()


# ------------------------------------------------------------------ the timeline

def _events(session: Session, user_id: int, since: datetime) -> list[tuple[datetime, str, str | None, str]]:
    """(when, kind, lab id, what happened) for everything since `since`."""
    out: list[tuple[datetime, str, str | None, str]] = []
    for e in _rows(session, AnalyticsEvent, user_id, since):
        if e.kind == "step" and e.lab_id:
            out.append((e.created_at, "step", e.lab_id, f"{e.chapter_id}|{e.step_index}"))
    for run in _rows(session, CheckRun, user_id, since):
        titles = _task_titles(run.lab_id)
        failing = [r for r in json.loads(run.results_json or "[]") if not r.get("passed")]
        what = f"Check in {_lab_title(run.lab_id)}, {_chapter(run.lab_id, run.chapter_id)}: {run.passed_count} of {run.total_count} tasks passing"
        if failing:
            first = failing[0]
            what += f"; failing \"{titles.get(first.get('task', ''), first.get('task', ''))}\": {str(first.get('message', ''))[:160]}"
            if len(failing) > 1:
                what += f" (and {len(failing) - 1} more)"
        out.append((run.created_at, "check", run.lab_id, what))
    for p in _rows(session, PredictAnswer, user_id, since):
        out.append((p.created_at, "predict", p.lab_id, f"{p.chapter_id}|{p.step_index}|{int(p.correct)}"))
    drills = {d.id: d for _, d in _drills()}
    for d in _rows(session, DrillAnswer, user_id, since):
        q = drills.get(d.drill_id)
        out.append((d.created_at, "drill", None, f"Daily drill {'answered right' if d.correct else 'answered wrong'}"
                    + (f": \"{q.question[:120]}\"" if q else "")))
    for d in _rows(session, DesignAnswer, user_id, since):
        out.append((d.created_at, "design", d.lab_id, f"Design answer in {_lab_title(d.lab_id)}, {_chapter(d.lab_id, d.chapter_id)}: scored {d.score} of {d.max_score}"))
    for r in _rows(session, LlmRequest, user_id, since):
        if r.endpoint in ("tutor", "review"):
            out.append((r.created_at, "tutor", r.lab_id, r.endpoint))
    for c in session.exec(select(Certificate).where(Certificate.user_id == user_id, Certificate.issued_at >= since)).all():
        out.append((c.issued_at, "certificate", c.lab_id, f"Certificate earned for {_lab_title(c.lab_id)}"))
    for cp in session.exec(select(ChapterProgress).where(ChapterProgress.user_id == user_id, col(ChapterProgress.completed_at).is_not(None),
                                                         ChapterProgress.completed_at >= since)).all():
        out.append((cp.completed_at, "completed", cp.lab_id, f"Completed {_lab_title(cp.lab_id)}, {_chapter(cp.lab_id, cp.chapter_id)}"))
    out.sort(key=lambda e: _utc(e[0]))
    return out


def _drills():
    try:
        from ..content import get_content
        return get_content().drills
    except Exception:
        return []


def _reading_sessions(steps: list[tuple[datetime, str, str]], zone: ZoneInfo) -> list[tuple[datetime, str]]:
    """Step visits grouped into reading sessions: one line per stretch in one chapter."""
    out = []
    group: list[tuple[datetime, str, str]] = []

    def flush():
        if not group:
            return
        lab_id = group[0][1]
        chapter_id = group[0][2].split("|")[0]
        idx = sorted({int(s[2].split("|")[1]) + 1 for s in group if s[2].split("|")[1].isdigit()})
        lab = jarvis._safe_lab(lab_id)
        total = len(lab.chapter_steps(chapter_id)) if lab and chapter_id in {c.id for c in lab.chapters} else None
        where = f"steps {idx[0]} to {idx[-1]}" if len(idx) > 1 else f"step {idx[0]}" if idx else ""
        start, end = _local(group[0][0], zone), _local(group[-1][0], zone)
        mins = _minutes([g[0] for g in group])
        when = f"{start:%H:%M}" if end - start < timedelta(minutes=2) else f"{start:%H:%M} to {end:%H:%M}"
        out.append((group[0][0], f"{when}: read {_lab_title(lab_id)}, {_chapter(lab_id, chapter_id)}, "
                                 f"{where}{f' of {total}' if total else ''} (about {_duration(mins)})"))
        group.clear()

    for s in steps:
        if group and (s[1] != group[-1][1] or s[2].split("|")[0] != group[-1][2].split("|")[0]
                      or _utc(s[0]) - _utc(group[-1][0]) > ACTIVE_GAP * 3):
            flush()
        group.append(s)
    flush()
    return out


def activity(session: Session, user: User, zone: ZoneInfo, days: int = 7, now: datetime | None = None) -> str:
    """The recent timeline, newest day first."""
    days = max(2, min(30, int(days or 7)))  # at least today and yesterday: "yesterday" must never be missed
    now = now or utcnow()
    today = _local(now, zone).date()
    start_day = today - timedelta(days=days - 1)
    since = datetime.combine(start_day, datetime.min.time(), zone).astimezone(timezone.utc).replace(tzinfo=None)
    events = _events(session, user.id, since)
    if not events:
        return f"Nothing recorded on LabBox in the last {days} day{'s' if days > 1 else ''}."
    by_day: dict = defaultdict(list)
    for e in events:
        by_day[_local(e[0], zone).date()].append(e)
    lines = [f"Their LabBox activity, last {days} day{'s' if days > 1 else ''} (times in {zone.key}):"]
    for day in sorted(by_day, reverse=True):
        evs = by_day[day]
        mins = _minutes([e[0] for e in evs])
        lines.append(f"\n{_day_name(day, today)}: about {_duration(mins)} active")
        items: list[tuple[datetime, str]] = _reading_sessions([(e[0], e[2], e[3]) for e in evs if e[1] == "step"], zone)
        predicts: dict = defaultdict(lambda: [0, 0])
        tutor: dict = defaultdict(int)
        for when, kind, lab_id, what in evs:
            if kind in ("check", "drill", "design", "certificate", "completed"):
                items.append((when, f"{_local(when, zone):%H:%M}: {what}"))
            elif kind == "predict":
                ch, _, right = what.split("|")
                predicts[(lab_id, ch)][0 if right == "1" else 1] += 1
            elif kind == "tutor":
                tutor[(lab_id, what)] += 1
        for (lab_id, ch), (right, wrong) in predicts.items():
            items.append((evs[-1][0], f"predictions in {_lab_title(lab_id)}, {_chapter(lab_id, ch)}: {right} right, {wrong} wrong"))
        for (lab_id, kind), n in tutor.items():
            items.append((evs[-1][0], f"asked the {'code review' if kind == 'review' else 'tutor'} {n} time{'s' if n > 1 else ''} in {_lab_title(lab_id)}"))
        lines += [f"- {text}" for _, text in sorted(items, key=lambda i: _utc(i[0]))]
    return _cut("\n".join(lines))


# ------------------------------------------------------------------ one lab

def _find_lab(lab: str | None, user_id: int, session: Session, page_lab: str | None):
    """The lab they named (id or title, loosely), else the one they are in, else the one they used last."""
    from ..labs import all_labs
    if lab:
        key = lab.lower().strip()
        labs = all_labs()
        for cand in labs:
            if key in (cand.id.lower(), cand.title.lower()):
                return cand
        for cand in labs:
            if key in cand.title.lower() or key in cand.id.lower() or cand.title.lower() in key:
                return cand
        return None
    if page_lab:
        return jarvis._safe_lab(page_lab)
    last = session.exec(select(ChapterProgress).where(ChapterProgress.user_id == user_id)
                        .order_by(col(ChapterProgress.updated_at).desc())).first()
    return jarvis._safe_lab(last.lab_id) if last else None


def lab_history(session: Session, user: User, zone: ZoneInfo, lab: str | None = None, page_lab: str | None = None) -> str:
    cfg = _find_lab(lab, user.id, session, page_lab)
    if not cfg:
        return f"No lab matches \"{lab}\"." if lab else "They have not started a lab yet."
    progress = {cp.chapter_id: cp for cp in session.exec(select(ChapterProgress).where(
        ChapterProgress.user_id == user.id, ChapterProgress.lab_id == cfg.id)).all()}
    tasks = {t.task_id: t for t in session.exec(select(TaskProgress).where(
        TaskProgress.user_id == user.id, TaskProgress.lab_id == cfg.id)).all()}
    if not progress and not tasks:
        return f"They have not started {cfg.title} yet ({len(cfg.chapters)} chapters)."
    runs = session.exec(select(CheckRun).where(CheckRun.user_id == user.id, CheckRun.lab_id == cfg.id)
                        .order_by(col(CheckRun.created_at))).all()
    fails: dict = defaultdict(lambda: [0, ""])
    for run in runs:
        for r in json.loads(run.results_json or "[]"):
            if not r.get("passed"):
                fails[r.get("task", "")][0] += 1
                fails[r.get("task", "")][1] = str(r.get("message", ""))[:200]
    moments: dict = defaultdict(list)
    for e in session.exec(select(AnalyticsEvent).where(AnalyticsEvent.user_id == user.id, AnalyticsEvent.lab_id == cfg.id,
                                                       AnalyticsEvent.kind == "step")).all():
        moments[e.chapter_id].append(e.created_at)
    for run in runs:
        moments[run.chapter_id].append(run.created_at)
    predicts: dict = defaultdict(lambda: [0, 0])
    seen: set = set()
    for p in session.exec(select(PredictAnswer).where(PredictAnswer.user_id == user.id, PredictAnswer.lab_id == cfg.id)
                          .order_by(col(PredictAnswer.created_at))).all():
        key = (p.chapter_id, p.step_index)
        if key not in seen:  # right first time, or not
            seen.add(key)
            predicts[p.chapter_id][0 if p.correct else 1] += 1
    passed = sum(1 for t in tasks.values() if t.passed)
    total = sum(len(c.tasks) for c in cfg.chapters)
    cert = session.exec(select(Certificate).where(Certificate.user_id == user.id, Certificate.lab_id == cfg.id)).first()
    lines = [f"{cfg.title}: {passed} of {total} tasks passed, about {_duration(sum(_minutes(m) for m in moments.values()))} spent"
             + (f"; certificate earned {_local(cert.issued_at, zone):%d %b}" if cert else "") + "."]
    for ch in cfg.chapters:
        cp = progress.get(ch.id)
        n_steps = len(cfg.chapter_steps(ch.id))
        if cp and cp.completed_at:
            state = f"completed {_local(cp.completed_at, zone):%d %b}"
        elif cp:
            state = f"in progress, at step {cp.current_step + 1} of {n_steps}"
        elif any(t.id in tasks for t in ch.tasks):
            state = "started"
        else:
            continue  # not opened: left out, the lab's chapter list is in get_progress
        mins = _minutes(moments.get(ch.id, []))
        lines.append(f"\nChapter {jarvis._chapter_number(cfg, ch.id)} \"{ch.title}\": {state}" + (f", about {_duration(mins)}" if mins > 1 else ""))
        for t in ch.tasks:
            tp = tasks.get(t.id)
            n_fail, last = fails.get(t.id, [0, ""])
            hints = f", {tp.hints_used} hint{'s' if tp.hints_used != 1 else ''} used" if tp and tp.hints_used else ""
            if tp and tp.passed:
                when = f" on {_local(tp.first_passed_at, zone):%d %b}" if tp.first_passed_at else ""
                extra = f" after {n_fail} failed Check{'s' if n_fail != 1 else ''}" if n_fail else " first time"
                lines.append(f"- \"{t.title}\": passed{when}{extra}{hints}")
            elif n_fail:
                lines.append(f"- \"{t.title}\": not passing yet, {n_fail} failed Check{'s' if n_fail != 1 else ''}{hints}; last reason: {last}")
            elif tp:
                lines.append(f"- \"{t.title}\": not checked yet{hints}")
        right, wrong = predicts.get(ch.id, [0, 0])
        if right or wrong:
            lines.append(f"- predictions: {right} right first time, {wrong} not")
    return _cut("\n".join(lines))


# ------------------------------------------------------------------ today, for the start of a conversation

def today(session: Session, user: User, zone: ZoneInfo, now: datetime | None = None) -> str | None:
    """One line: how long they have been on LabBox today, Checks, chapters completed, the drill. None for a quiet day."""
    now = now or utcnow()
    day = _local(now, zone).date()
    since = datetime.combine(day, datetime.min.time(), zone).astimezone(timezone.utc).replace(tzinfo=None)
    events = _events(session, user.id, since)
    if not events:
        return None
    parts = [f"about {_duration(_minutes([e[0] for e in events]))} on LabBox"]
    labs = []
    for _, kind, lab_id, _what in events:
        if lab_id and kind == "step" and _lab_title(lab_id) not in labs:
            labs.append(_lab_title(lab_id))
    if labs:
        parts[0] += f" ({', '.join(labs[:3])})"
    checks = [e for e in events if e[1] == "check"]
    if checks:
        parts.append(f"{len(checks)} Check{'s' if len(checks) > 1 else ''} pressed, the last one: {checks[-1][3].split(': ', 1)[-1]}")
    done = [e[3] for e in events if e[1] == "completed"]
    if done:
        parts.append("; ".join(done))
    drills = [e for e in events if e[1] == "drill"]
    if drills:
        parts.append("the daily drill " + ("answered right" if "right" in drills[-1][3] else "answered wrong"))
    return "Today so far: " + "; ".join(parts) + "."


def run(session: Session, user: User, name: str, arguments: str | None, zone: ZoneInfo, page_lab: str | None,
        now: datetime | None = None) -> str:
    try:
        args = json.loads(arguments or "{}") or {}
    except ValueError:
        args = {}
    if name == "get_activity":
        days = args.get("days", 7)
        return activity(session, user, zone, days if isinstance(days, int) else 7, now=now)
    if name == "get_lab_history":
        return lab_history(session, user, zone, str(args.get("lab") or "") or None, page_lab)
    return f"Unknown tool {name}."
