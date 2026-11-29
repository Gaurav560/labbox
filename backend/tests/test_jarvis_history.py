"""Jarvis knows LabBox, step 2: everything that happened in LabBox (app/jarvis_live/history.py). Built from rows the app
already records; times are the learner's (IST unless they chose another zone)."""
import json
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import Session

from app import engagement
from app.config import get_settings
from app.db import engine
from app.jarvis_live import context, history
from app.labs import get_lab, init_labs
from app.models import (AnalyticsEvent, ChapterProgress, CheckRun, DrillAnswer, PredictAnswer, TaskProgress, User)

IST = ZoneInfo("Asia/Kolkata")


@pytest.fixture(autouse=True)
def _labs():
    init_labs(get_settings().LABS_DIR)  # the real labs: titles, chapters, tasks
NOW = datetime(2026, 11, 29, 16, 0)  # naive UTC: 21:30 in India on Sunday 29 November


def ist(day: int, h: int, m: int = 0) -> datetime:
    """A naive UTC time that is h:m in India on `day` November 2026."""
    return datetime(2026, 11, day, h, m) - timedelta(hours=5, minutes=30)


def _learner(s: Session) -> User:
    u = User(username=f"hist{random.randint(10**6, 10**7)}", password_hash="x")
    s.add(u)
    s.commit()
    s.refresh(u)
    p = engagement.get_profile(s, u.id)
    p.display_name = "Meera Joshi"
    s.add(p)
    s.commit()
    return u


def _story(s: Session, u: User):
    """Yesterday: chapter 1 read and done. Today: chapter 2, a failing Check, then a passing one, a drill."""
    lab = get_lab("python-basics")
    ch1, ch2 = lab.chapters[0], lab.chapters[1]
    t2 = ch2.tasks[0]
    for i, minute in enumerate((0, 4, 9, 15)):
        s.add(AnalyticsEvent(user_id=u.id, kind="step", lab_id=lab.id, chapter_id=ch1.id, step_index=i, created_at=ist(28, 20, minute)))
    s.add(ChapterProgress(user_id=u.id, lab_id=lab.id, chapter_id=ch1.id, current_step=5, completed_at=ist(28, 20, 20)))
    for i, minute in enumerate((0, 6, 12)):
        s.add(AnalyticsEvent(user_id=u.id, kind="step", lab_id=lab.id, chapter_id=ch2.id, step_index=i, created_at=ist(29, 21, minute)))
    s.add(CheckRun(user_id=u.id, lab_id=lab.id, chapter_id=ch2.id, passed_count=0, total_count=1, output_tail="", duration_ms=900,
                   results_json=json.dumps([{"task": t2.id, "passed": False, "message": "Expected 3 lines, got 2"}]), created_at=ist(29, 21, 14)))
    s.add(CheckRun(user_id=u.id, lab_id=lab.id, chapter_id=ch2.id, passed_count=1, total_count=1, output_tail="", duration_ms=800,
                   results_json=json.dumps([{"task": t2.id, "passed": True, "message": "ok"}]), created_at=ist(29, 21, 20)))
    s.add(TaskProgress(user_id=u.id, lab_id=lab.id, task_id=t2.id, chapter_id=ch2.id, passed=True, hints_used=1, first_passed_at=ist(29, 21, 20)))
    s.add(ChapterProgress(user_id=u.id, lab_id=lab.id, chapter_id=ch2.id, current_step=3))
    s.add(PredictAnswer(user_id=u.id, lab_id=lab.id, chapter_id=ch2.id, step_index=1, choice=0, correct=False, created_at=ist(29, 21, 5)))
    s.add(PredictAnswer(user_id=u.id, lab_id=lab.id, chapter_id=ch2.id, step_index=1, choice=1, correct=True, created_at=ist(29, 21, 6)))
    s.add(DrillAnswer(user_id=u.id, day=datetime(2026, 11, 29).date(), drill_id="nope", choice=0, correct=True, created_at=ist(29, 21, 25)))
    s.commit()
    return lab, ch1, ch2, t2


def test_the_timeline_is_told_day_by_day_in_their_time():
    with Session(engine) as s:
        u = _learner(s)
        lab, ch1, ch2, t2 = _story(s, u)
        text = history.activity(s, u, IST, days=7, now=NOW)
    today = text.index("Today (Sun 29 Nov)")
    yesterday = text.index("Yesterday (Sat 28 Nov)")
    assert today < yesterday  # newest first
    assert f"read Python from zero, chapter 1 \"{ch1.title}\"" in text and "20:00 to 20:15" in text  # times in India
    assert f"Completed Python from zero, chapter 1 \"{ch1.title}\"" in text
    assert f"21:14: Check in Python from zero, chapter 2 \"{ch2.title}\": 0 of 1 tasks passing; failing \"{t2.title}\": Expected 3 lines, got 2" in text
    assert "21:20: Check in Python from zero" in text and "1 of 1 tasks passing" in text
    assert "predictions in Python from zero" in text and "1 right, 1 wrong" in text
    assert "Daily drill answered right" in text
    with Session(engine) as s:
        two = history.activity(s, s.get(User, u.id), IST, days=1, now=NOW)  # "yesterday" is always covered
        assert "last 2 days" in two and "Yesterday (Sat 28 Nov)" in two


def test_a_lab_is_told_chapter_by_chapter_with_struggles_and_hints():
    with Session(engine) as s:
        u = _learner(s)
        lab, ch1, ch2, t2 = _story(s, u)
        text = history.lab_history(s, u, IST, "python", None)  # a loose name finds the lab
        assert history.lab_history(s, u, IST, None, lab.id) == text  # or the lab they are in
        assert history.lab_history(s, u, IST, "no such lab", None) == 'No lab matches "no such lab".'
    assert text.startswith("Python from zero: 1 of ")
    assert f"Chapter 1 \"{ch1.title}\": completed 28 Nov" in text
    assert f"Chapter 2 \"{ch2.title}\": in progress, at step 4 of" in text
    assert f"\"{t2.title}\": passed on 29 Nov after 1 failed Check, 1 hint used" in text
    assert "predictions: 0 right first time, 1 not" in text
    assert "Chapter 3" not in text  # chapters never opened are left out


def test_today_so_far_opens_every_conversation():
    with Session(engine) as s:
        u = _learner(s)
        assert history.today(s, u, IST, now=NOW) is None  # a quiet day says nothing
        _story(s, u)
        line = history.today(s, u, IST, now=NOW)
        ctx = context.build(s, u, now=NOW)
    assert line.startswith("Today so far: about ") and "(Python from zero)" in line
    assert "2 Checks pressed, the last one: 1 of 1 tasks passing" in line and "the daily drill answered right" in line
    assert line in ctx.text  # in what Jarvis knows when the conversation starts


def test_the_tools_read_their_arguments_and_survive_bad_ones():
    with Session(engine) as s:
        u = _learner(s)
        _story(s, u)
        assert history.run(s, u, "get_activity", '{"days": 1}', IST, None, now=NOW).startswith("Their LabBox activity, last 2 days")
        assert history.run(s, u, "get_activity", "not json", IST, None, now=NOW).startswith("Their LabBox activity, last 7 days")
        assert history.run(s, u, "get_lab_history", '{"lab": "Python from zero"}', IST, None).startswith("Python from zero")
        assert history.run(s, u, "get_lab_history", None, IST, "python-basics").startswith("Python from zero")
    assert {t["name"] for t in history.TOOLS} == {"get_activity", "get_lab_history"}


# ---------------------------------------------------------------- opening places (navigate.py)

from app import slots  # noqa: E402
from app.jarvis_live import navigate  # noqa: E402


def test_he_finds_the_place_they_ask_for(monkeypatch):
    monkeypatch.setattr(slots, "access", lambda s, u, lab: "open")
    lab = get_lab("python-basics")
    ch1, ch2 = lab.chapters[0], lab.chapters[1]
    n2 = len(lab.chapter_steps(ch2.id))
    here = {"lab": lab.id, "chapter": ch1.id, "step": 2}
    with Session(engine) as s:
        u = _learner(s)
        go = lambda args, page=here: navigate.resolve(s, u, args, page)  # noqa: E731
        assert go({"chapter": "2"})[0] == {"lab": lab.id, "chapter": ch2.id, "step": None}
        assert go({"chapter": "next"})[0]["chapter"] == ch2.id
        assert go({"step": "next"})[0] == {"lab": lab.id, "chapter": ch1.id, "step": 3}
        assert go({"step": "previous"})[0]["step"] == 1
        assert go({"chapter": "2", "step": "last"})[0]["step"] == n2 - 1
        assert go({"chapter": ch2.title.lower()})[0]["chapter"] == ch2.id  # by title
        target, where = go({"chapter": "1", "step": "1"})
        assert target["step"] == 0 and where.startswith(f'Python from zero, chapter 1 "{ch1.title}", step 1')
        assert go({"lab": "python"}, {})[0]["lab"] == lab.id  # a loose name, from anywhere
        assert go({"chapter": "previous"})[0] is None  # chapter 1 has none before it
        assert "there is no chapter 99" in go({"chapter": "99"})[1]
        assert f"has steps 1 to {n2}" in go({"chapter": "2", "step": "500"})[1]
        assert "no lab matches" in go({"lab": "cooking"})[1].lower()
        monkeypatch.setattr(slots, "access", lambda s, u, lab: "locked")
        target, why = go({"lab": "Python"}, {})
        assert target is None and "locked" in why and "do not open it" in why


def test_he_can_take_them_out_of_the_lab_to_the_dashboard_or_a_course_page():
    with Session(engine) as s:
        u = _learner(s)
        here = {"lab": "python-basics", "chapter": get_lab("python-basics").chapters[0].id}
        assert navigate.resolve(s, u, {"place": "dashboard"}, here)[0] == {"path": "/labs"}
        assert navigate.resolve(s, u, {"lab": "home"}, here)[0] == {"path": "/labs"}  # "go home", "close this lab"
        target, where = navigate.resolve(s, u, {"place": "course"}, here)
        assert target == {"path": "/courses/python-basics"} and where == "the course page of Python from zero"
