"""Jarvis, the learner's realtime voice assistant (owner, 28 November). The fake provider is on (conftest): no test
ever calls OpenAI. Budgets and trial counts are site-wide, so a fixture lifts them for this module and puts the site's
settings back afterwards."""
import json
import random
from datetime import timedelta
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import jarvis
from app.db import engine
from app.models import CheckRun, JarvisSession, SiteSetting, User

LAB = "python-basics"


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    from app import shared

    shared.forget_hits()  # this module signs up many learners; the per-address sign-up limit starts clean
    with TestClient(app) as c:
        with Session(engine) as s:
            before = {k: s.get(SiteSetting, k).value if s.get(SiteSetting, k) else None for k in jarvis.SETTING_KEYS}
            jarvis.set_settings(s, {"jarvis_daily_usd": 1e6, "jarvis_monthly_usd": 1e6, "jarvis_trials_per_day": 1e6}, None)
        yield c
        with Session(engine) as s:
            for k, v in before.items():
                row = s.get(SiteSetting, k)
                if v is None and row is not None:
                    s.delete(row)
                elif v is not None:
                    row.value = v
                    s.add(row)
            s.commit()
    shared.forget_hits()


def signup(api: TestClient, plan: str = "free", admin: bool = False) -> tuple[dict, int]:
    r = api.post("/api/auth/signup", json={"username": f"jv{random.randint(0, 10**9)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["id"]
    with Session(engine) as s:
        u = s.get(User, uid)
        u.plan, u.is_admin = plan, admin
        s.add(u)
        s.commit()
    return {"Authorization": f"Bearer {r.json()['token']}"}, uid


def start(api, h, **body):
    return api.post("/api/jarvis/session", json={"lab_id": LAB, "chapter_id": "first-program", "step": 0, **body}, headers=h)


def test_a_free_learner_gets_one_trial_then_the_pro_lock(api):
    h, uid = signup(api)
    st = api.get("/api/jarvis/status", headers=h).json()
    assert st["plan"] == "free" and st["kind"] == "trial" and st["seconds_left"] == 180
    r = start(api, h)
    assert r.status_code == 200, r.text
    assert r.json()["kind"] == "trial" and r.json()["client_secret"].startswith("ek_") and r.json()["max_seconds"] == 180
    st = api.get("/api/jarvis/status", headers=h).json()
    assert st["kind"] == "locked" and st["trial_used"] and "Pro" in st["reason"]
    assert start(api, h).status_code == 403


def test_pro_and_admins_talk_up_to_the_daily_minutes(api):
    h, uid = signup(api, plan="pro")
    st = api.get("/api/jarvis/status", headers=h).json()
    assert st["kind"] == "pro" and st["seconds_left"] == 20 * 60
    sid = start(api, h).json()["session_id"]
    out = api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 3600}, headers=h).json()
    assert not out["stop"] and out["seconds_left"] > 20 * 60 - 10
    # The browser cannot claim more time than has passed (plus a few seconds).
    with Session(engine) as s:
        js = s.get(JarvisSession, sid)
        js.seconds = 20 * 60
        s.add(js)
        s.commit()
    assert api.get("/api/jarvis/status", headers=h).json()["kind"] == "locked"
    ha, _ = signup(api, admin=True)
    assert api.get("/api/jarvis/status", headers=ha).json()["kind"] == "pro"


def test_the_heartbeat_counts_cost_and_stops_at_the_limit(api):
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    usage = {"input_token_details": {"audio_tokens": 1000, "text_tokens": 2000, "cached_tokens_details": {"text_tokens": 1500, "audio_tokens": 0}},
             "output_token_details": {"audio_tokens": 500, "text_tokens": 50}}
    out = api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 3, "usage": [usage]}, headers=h).json()
    # 1000 audio in at $10/M, 500 text in at $0.60/M, 1500 cached text at $0.06/M, 500 audio out at $20/M, 50 text out at $2.40/M
    expected = (1000 * 10 + 500 * 0.6 + 1500 * 0.06 + 500 * 20 + 50 * 2.4) / 1e6
    assert abs(out["cost_usd"] - round(expected, 4)) < 1e-6 and not out["stop"]
    with Session(engine) as s:
        js = s.get(JarvisSession, sid)
        assert (js.audio_in_tokens, js.text_in_tokens, js.text_cached_tokens, js.audio_out_tokens) == (1000, 500, 1500, 500)
        js.max_seconds = 2
        s.add(js)
        s.commit()
    out = api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 3}, headers=h).json()
    assert out["stop"] and out["seconds_left"] == 0


def test_the_daily_budget_locks_everyone(api):
    h, uid = signup(api, plan="pro")
    with Session(engine) as s:
        spent = jarvis.spent_usd(s, jarvis._day_start(jarvis.utcnow()))
        jarvis.set_settings(s, {"jarvis_daily_usd": spent}, None)  # already used up
    try:
        st = api.get("/api/jarvis/status", headers=h).json()
        assert st["kind"] == "locked" and "off duty" in st["reason"]
        assert start(api, h).status_code == 403
    finally:
        with Session(engine) as s:
            jarvis.set_settings(s, {"jarvis_daily_usd": 1e6}, None)


def test_jarvis_knows_the_learner_and_where_they_are(api):
    h, uid = signup(api, plan="pro")
    with Session(engine) as s:
        user = s.get(User, uid)
        s.add(CheckRun(user_id=uid, lab_id=LAB, chapter_id="first-program", passed_count=0, total_count=2, output_tail="",
                       duration_ms=10, results_json='[{"task": "print_hello", "passed": false, "message": "x"}]'))
        s.add(CheckRun(user_id=uid, lab_id=LAB, chapter_id="first-program", passed_count=0, total_count=2, output_tail="",
                       duration_ms=10, results_json='[{"task": "print_hello", "passed": false, "message": "x"}]'))
        s.commit()
        text = jarvis.instructions(s, user, LAB, "first-program", 0)
    # The username is an internal id, never a name to say (specs/jarvis-realtime.md, 4.1).
    assert "You are Jarvis" in text and user.username not in text and "Their name is not known" in text
    assert "Python from zero" in text or "python" in text.lower()
    assert "step 1" in text and "Right now they are in the lab" in text


def test_tools_answer_from_the_lesson_and_the_learners_own_work(api):
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    step = api.post(f"/api/jarvis/session/{sid}/tool", json={"name": "get_current_step", "step": 0}, headers=h).json()["output"]
    assert step.startswith("Step ")
    prog = api.post(f"/api/jarvis/session/{sid}/tool", json={"name": "get_progress"}, headers=h).json()["output"]
    assert "Labs on LabBox" in prog
    # Someone else's conversation is not yours.
    h2, _ = signup(api, plan="pro")
    assert api.post(f"/api/jarvis/session/{sid}/tool", json={"name": "get_task"}, headers=h2).status_code == 404


def test_no_tool_ever_returns_a_solution_line(api):
    from app import tutor
    from app.labs import get_lab

    h, uid = signup(api, plan="pro")
    lab = get_lab(LAB)
    secrets = tutor.solution_lines(lab)
    for chapter in lab.chapters[:4]:
        sid = start(api, h, chapter_id=chapter.id).json()["session_id"]
        for i, st in enumerate(lab.chapter_steps(chapter.id)):
            if not st.task:
                continue
            for name in ("get_task", "get_current_step", "get_my_code", "get_last_check"):
                out = api.post(f"/api/jarvis/session/{sid}/tool", json={"name": name, "step": i}, headers=h).json()["output"]
                assert not any(line in tutor._code(out) for line in secrets), (chapter.id, name)


def test_admins_set_plans_and_see_the_spend(api):
    ha, _ = signup(api, admin=True)
    h, uid = signup(api)
    assert api.put(f"/api/admin/learners/{uid}/plan", json={"plan": "pro"}, headers=ha).json() == {"plan": "pro"}
    assert api.get("/api/jarvis/status", headers=h).json()["plan"] == "pro"
    assert api.put(f"/api/admin/learners/{uid}/plan", json={"plan": "gold"}, headers=ha).status_code == 422
    assert api.put(f"/api/admin/learners/{uid}/plan", json={"plan": "pro"}, headers=h).status_code == 403
    summary = api.get("/api/admin/jarvis", headers=ha).json()
    assert {"today_usd", "month_usd", "settings", "recent"} <= set(summary)
    assert api.get("/api/admin/jarvis", headers=h).status_code == 403
    me = api.get("/api/me", headers=h).json()
    assert me["plan"] == "pro"


def test_usage_from_event_bills_cached_tokens_apart():
    u = jarvis.usage_from_event({"input_token_details": {"audio_tokens": 100, "text_tokens": 50,
                                                         "cached_tokens_details": {"audio_tokens": 40, "text_tokens": 20}},
                                 "output_token_details": {"audio_tokens": 70, "text_tokens": 5}})
    assert (u.audio_in, u.audio_cached, u.text_in, u.text_cached, u.audio_out, u.text_out) == (60, 40, 30, 20, 70, 5)


# ---------- step 2: noticing when a learner is stuck ----------

TASK_STEP = 7  # python-basics, chapter first-program: the "Pocket says hello" task (hello_pocket)


def _fail(uid: int, task: str = "hello_pocket", passed: bool = False) -> None:
    with Session(engine) as s:
        s.add(CheckRun(user_id=uid, lab_id=LAB, chapter_id="first-program", passed_count=int(passed), total_count=2, output_tail="",
                       duration_ms=10, results_json=f'[{{"task": "{task}", "passed": {str(passed).lower()}, "message": "Expected two lines"}}]'))
        s.commit()


def nudge(api, h, step=TASK_STEP, idle=0):
    return api.get("/api/jarvis/nudge", params={"lab_id": LAB, "chapter_id": "first-program", "step": step, "idle": idle}, headers=h).json()


def test_three_failed_checks_in_a_row_bring_an_offer_of_help(api):
    h, uid = signup(api)
    _fail(uid); _fail(uid)
    assert nudge(api, h)["nudge"] is False  # two is not yet stuck
    _fail(uid)
    n = nudge(api, h)
    assert n["nudge"] and n["reason"] == "fails" and n["task_id"] == "hello_pocket" and "3 checks" in n["line"]
    # A pass ends the streak: no more offers on that task.
    _fail(uid, passed=True)
    assert nudge(api, h)["nudge"] is False


def test_every_hint_used_or_a_long_pause_bring_an_offer(api):
    from app.models import TaskProgress

    h, uid = signup(api)
    assert nudge(api, h, idle=60)["nudge"] is False
    n = nudge(api, h, idle=9 * 60)
    assert n["nudge"] and n["reason"] == "idle" and "9 minutes" in n["line"]
    with Session(engine) as s:
        from app.labs import get_lab
        hints = len(get_lab(LAB).task("first-program", "hello_pocket").hints)
        s.add(TaskProgress(user_id=uid, lab_id=LAB, task_id="hello_pocket", chapter_id="first-program", hints_used=hints))
        s.commit()
    assert nudge(api, h)["reason"] == "hints"


def test_no_offer_off_a_task_step_or_for_a_passed_task(api):
    h, uid = signup(api)
    _fail(uid); _fail(uid); _fail(uid)
    assert nudge(api, h, step=0)["nudge"] is False  # the story step has no task
    with Session(engine) as s:
        from app.models import TaskProgress
        s.add(TaskProgress(user_id=uid, lab_id=LAB, task_id="hello_pocket", chapter_id="first-program", passed=True))
        s.commit()
    assert nudge(api, h)["nudge"] is False


def test_accepting_the_offer_tells_jarvis_why(api):
    h, uid = signup(api, plan="pro")
    _fail(uid); _fail(uid); _fail(uid)
    with Session(engine) as s:
        user = s.get(User, uid)
        n = jarvis.nudge(s, user, LAB, "first-program", TASK_STEP)
        text = jarvis.instructions(s, user, LAB, "first-program", TASK_STEP, n.detail)
    assert "Why this conversation started" in text and "failed 3 checks" in text and "Expected two lines" in text
    r = api.post("/api/jarvis/session", json={"lab_id": LAB, "chapter_id": "first-program", "step": TASK_STEP, "reason": "fails"}, headers=h)
    assert r.status_code == 200, r.text


# ---------- step 3: welcome, and memory across conversations ----------

def test_a_new_learner_is_welcomed_and_a_returning_one_after_a_while(api):
    from datetime import timedelta

    from app.models import ChapterProgress, utcnow

    h, uid = signup(api)
    w = api.get("/api/jarvis/welcome", headers=h).json()
    assert w["show"] and w["kind"] == "new" and "Welcome to LabBox" in w["line"]
    with Session(engine) as s:
        s.add(ChapterProgress(user_id=uid, lab_id=LAB, chapter_id="first-program", updated_at=utcnow()))
        s.commit()
    assert api.get("/api/jarvis/welcome", headers=h).json()["show"] is False  # was here a moment ago
    with Session(engine) as s:
        cp = s.get(ChapterProgress, (uid, LAB, "first-program"))
        cp.updated_at = utcnow() - timedelta(days=2)
        s.add(cp)
        s.commit()
    w = api.get("/api/jarvis/welcome", headers=h).json()
    assert w["show"] and w["kind"] == "back" and "2 days ago" in w["line"]
    assert w["continue_url"] == f"/labs/{LAB}?chapter=first-program"
    # Talking from the welcome tells Jarvis why.
    hp, up = signup(api, plan="pro")
    r = api.post("/api/jarvis/session", json={"reason": "welcome"}, headers=hp)
    assert r.status_code == 200, r.text


def test_the_goal_reads_as_its_title(api):
    from app import engagement

    h, uid = signup(api)
    with Session(engine) as s:
        p = engagement.get_profile(s, uid)
        p.goal = "backend-job"
        s.add(p)
        s.commit()
    w = api.get("/api/jarvis/welcome", headers=h).json()
    assert w["line"] == "Welcome to LabBox. Shall I help you choose your first lab?"  # the specification's line (7.2)
    with Session(engine) as s:  # the goal reaches Jarvis as its title, not its id
        assert "Their goal, from sign-up: Get a backend job." in jarvis.instructions(s, s.get(User, uid), None, None, None)


def test_jarvis_remembers_earlier_conversations_for_pro_only(api):
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 5, "ended": True,
             "summary": "Meera struggled with print() and quotes; we fixed the missing closing quote together."}, headers=h)
    with Session(engine) as s:
        assert "closing quote" in s.get(JarvisSession, sid).summary
        text = jarvis.instructions(s, s.get(User, uid), LAB, "first-program", 0)
    assert "What you remember from your earlier conversations" in text and "closing quote" in text
    # A free learner's trial conversation is not carried into anything.
    hf, uf = signup(api)
    sidf = start(api, hf).json()["session_id"]
    api.post(f"/api/jarvis/session/{sidf}/heartbeat", json={"seconds": 5, "ended": True, "summary": "secret trial note"}, headers=hf)
    with Session(engine) as s:
        assert "secret trial note" not in jarvis.instructions(s, s.get(User, uf), LAB, "first-program", 0)


def test_jarvis_cheers_a_first_task_a_chapter_and_a_finished_lab(api):
    from datetime import timedelta

    from app.models import Certificate, ChapterProgress, TaskProgress, utcnow

    h, uid = signup(api, plan="pro")
    q = {"lab_id": LAB, "chapter_id": "first-program"}
    assert api.get("/api/jarvis/cheer", params=q, headers=h).json()["show"] is False
    with Session(engine) as s:
        s.add(TaskProgress(user_id=uid, lab_id=LAB, task_id="hello_pocket", chapter_id="first-program", passed=True, first_passed_at=utcnow()))
        s.commit()
    c = api.get("/api/jarvis/cheer", params=q, headers=h).json()
    assert c["show"] and c["kind"] == "first" and "first task passes" in c["line"]
    with Session(engine) as s:
        s.add(ChapterProgress(user_id=uid, lab_id=LAB, chapter_id="first-program", completed_at=utcnow()))
        s.commit()
    c = api.get("/api/jarvis/cheer", params=q, headers=h).json()
    assert c["kind"] == "chapter" and c["line"].startswith("Chapter 1 done") and "Next is chapter 2" in c["line"]
    assert c["link_url"].startswith(f"/labs/{LAB}?chapter=")
    # Talking from a cheer tells Jarvis what happened.
    with Session(engine) as s:
        detail = jarvis.cheer(s, s.get(User, uid), LAB, "first-program").detail
        assert "Why this conversation started: they just passed every task in chapter 1" in jarvis.instructions(s, s.get(User, uid), LAB, "first-program", 0, detail)
    assert start(api, h, reason="cheer").status_code == 200
    with Session(engine) as s:
        s.add(Certificate(id=f"T{random.randint(10**6, 10**7)}", user_id=uid, lab_id=LAB, name="Meera", tasks_passed=30, tasks_total=36, chapters_total=19))
        s.commit()
    c = api.get("/api/jarvis/cheer", params=q, headers=h).json()
    assert c["kind"] == "lab" and "certificate is ready" in c["line"] and c["link_url"].startswith("/c/")
    # Old news is not news.
    with Session(engine) as s:
        cert = s.exec(select(Certificate).where(Certificate.user_id == uid)).one()
        cert.issued_at = utcnow() - timedelta(hours=1)
        cp = s.get(ChapterProgress, (uid, LAB, "first-program"))
        cp.completed_at = utcnow() - timedelta(hours=1)
        tp = s.get(TaskProgress, (uid, LAB, "hello_pocket"))
        tp.first_passed_at = utcnow() - timedelta(hours=1)
        s.add_all([cert, cp, tp])
        s.commit()
    assert api.get("/api/jarvis/cheer", params=q, headers=h).json()["show"] is False


def test_learners_set_jarvis_to_talk_first_or_off_and_read_what_he_sees(api):
    from app.models import TaskProgress, utcnow

    h, uid = signup(api)
    st = api.get("/api/jarvis/status", headers=h).json()
    assert st["mode"] == "tap" and st["note_seen"] is False
    st = api.put("/api/jarvis/settings", json={"note_seen": True, "mode": "first"}, headers=h).json()
    assert st["mode"] == "first" and st["note_seen"] is True
    assert api.put("/api/jarvis/settings", json={"mode": "loud"}, headers=h).status_code == 422
    # Off: no welcome, no offers, no cheers.
    api.put("/api/jarvis/settings", json={"mode": "off"}, headers=h)
    assert api.get("/api/jarvis/welcome", headers=h).json()["show"] is False
    with Session(engine) as s:
        for _ in range(3):
            s.add(CheckRun(user_id=uid, lab_id=LAB, chapter_id="first-program", passed_count=0, total_count=2, output_tail="", duration_ms=10,
                           results_json='[{"task": "hello_pocket", "passed": false, "message": "Expected two lines"}]'))
        s.add(TaskProgress(user_id=uid, lab_id=LAB, task_id="fix_first_errors", chapter_id="first-program", passed=True, first_passed_at=utcnow()))
        s.commit()
    step = next(i for i, st in enumerate(jarvis.get_lab(LAB).chapter_steps("first-program")) if st.task == "hello_pocket")
    assert api.get("/api/jarvis/nudge", params={"lab_id": LAB, "chapter_id": "first-program", "step": step}, headers=h).json()["nudge"] is False
    assert api.get("/api/jarvis/cheer", params={"lab_id": LAB, "chapter_id": "first-program"}, headers=h).json()["show"] is False
    api.put("/api/jarvis/settings", json={"mode": "tap"}, headers=h)
    assert api.get("/api/jarvis/nudge", params={"lab_id": LAB, "chapter_id": "first-program", "step": step}, headers=h).json()["nudge"] is True


def test_a_learner_can_make_jarvis_forget(api):
    h, uid = signup(api, plan="pro")
    for note in ("Likes short answers.", "Struggled with loops."):
        sid = start(api, h).json()["session_id"]
        api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 5, "ended": True, "summary": note}, headers=h)
    assert api.get("/api/jarvis/status", headers=h).json()["memories"] == 2
    assert api.delete("/api/jarvis/memory", headers=h).json() == {"forgotten": 2}
    assert api.get("/api/jarvis/status", headers=h).json()["memories"] == 0
    with Session(engine) as s:
        assert "Struggled with loops" not in jarvis.instructions(s, s.get(User, uid), LAB, "first-program", 0)
        assert len(s.exec(select(JarvisSession).where(JarvisSession.user_id == uid)).all()) == 2  # the record of time and cost stays


# ---------- specs/jarvis-realtime.md: voice, names, time, sessions, usage ----------

def test_the_voice_comes_from_one_place_and_the_audition_uses_the_same_words():
    s = jarvis.get_settings()
    audio = jarvis.voice_settings()
    assert audio["output"]["voice"] == s.JARVIS_VOICE == "verse"
    assert audio["input"]["turn_detection"]["type"] == "semantic_vad"
    assert audio["input"]["transcription"] == {"model": s.JARVIS_TRANSCRIBE_MODEL}
    assert jarvis.VOICE_DIRECTION in jarvis.PERSONA
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("jv", Path(__file__).resolve().parents[2] / "tools" / "jarvis_voices.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    assert tool.DELIVERY["cinematic"] == jarvis.VOICE_DIRECTION  # what the owner auditioned is what learners hear


def test_a_real_name_is_used_and_a_username_never(api):
    from app import engagement

    h, uid = signup(api, plan="pro")
    with Session(engine) as s:
        p = engagement.get_profile(s, uid)
        p.display_name = "Meera Joshi"
        s.add(p)
        s.commit()
        text = jarvis.instructions(s, s.get(User, uid), None, None, None)
    assert "Learner's name: Meera Joshi (address them as Meera)." in text
    assert api.get("/api/jarvis/welcome", headers=h).json()["line"].startswith("Welcome to LabBox, Meera.")


def test_the_evening_ends_at_nine():
    from app.models import UserProfile

    p = UserProfile(user_id=1, timezone="Asia/Kolkata")
    at = lambda h: jarvis.datetime(2026, 11, 28, h, 30) - timedelta(hours=5, minutes=30)  # noqa: E731
    assert "(morning" in jarvis._local_time(p, at(5)) and "(afternoon" in jarvis._local_time(p, at(12))
    assert "(evening" in jarvis._local_time(p, at(20)) and "(night" in jarvis._local_time(p, at(21))
    assert "(night" in jarvis._local_time(p, at(4))


def test_a_new_conversation_ends_the_one_in_another_tab(api):
    h, uid = signup(api, plan="pro")
    first = start(api, h).json()["session_id"]
    api.post(f"/api/jarvis/session/{first}/heartbeat", json={"seconds": 2}, headers=h)
    second = start(api, h).json()["session_id"]
    out = api.post(f"/api/jarvis/session/{first}/heartbeat", json={"seconds": 4}, headers=h).json()
    assert out["stop"] and out["kind"] == "replaced" and "other tab" in out["reason"]
    assert not api.post(f"/api/jarvis/session/{second}/heartbeat", json={"seconds": 1}, headers=h).json()["stop"]
    with Session(engine) as s:
        js = s.get(JarvisSession, first)
        assert js.ended_at is not None and js.end_reason == "replaced"
        new = s.get(JarvisSession, second)
        assert new.model == jarvis.get_settings().JARVIS_MODEL and new.voice == "verse"


def test_starting_is_rate_limited(api):
    h, uid = signup(api, plan="pro")
    codes = [start(api, h).status_code for _ in range(jarvis.STARTS_PER_MINUTE + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}


def test_a_reply_is_counted_once_whoever_reports_it(api):
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    usage = {"input_token_details": {"audio_tokens": 1000}, "output_token_details": {"audio_tokens": 500}}
    one = (1000 * 10 + 500 * 20) / 1e6
    with Session(engine) as s:  # LabBox's own connection saw the reply first
        js = s.get(JarvisSession, sid)
        assert jarvis.count_usage(js, "resp_1", usage)
        js.usage_source = "server"
        s.add(js)
        s.commit()
    out = api.post(f"/api/jarvis/session/{sid}/heartbeat", headers=h, json={"seconds": 2, "usage": [
        {"response_id": "resp_1", "usage": usage}, {"response_id": "resp_2", "usage": usage}]}).json()
    assert abs(out["cost_usd"] - round(2 * one, 4)) < 1e-6  # resp_1 once, resp_2 once
    out = api.post(f"/api/jarvis/session/{sid}/heartbeat", headers=h, json={"seconds": 3, "usage": [
        {"response_id": "resp_2", "usage": usage}]}).json()
    assert abs(out["cost_usd"] - round(2 * one, 4)) < 1e-6


def test_at_the_limit_he_says_goodbye_then_the_server_ends_the_call(api, monkeypatch):
    calls = []

    async def fake_hangup(call_id):
        calls.append(call_id)

    monkeypatch.setattr(jarvis, "hangup", fake_hangup)
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    with Session(engine) as s:
        js = s.get(JarvisSession, sid)
        js.max_seconds = 1
        s.add(js)
        s.commit()
    out = api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 2, "call_id": "rtc_test"}, headers=h).json()
    assert out["stop"] and out["kind"] == "limit" and calls == []  # first: time for his goodbye sentence
    monkeypatch.setattr(jarvis, "GOODBYE_SECONDS", -1)
    api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 3}, headers=h)
    assert calls == ["rtc_test"]  # then the server ends it, whatever the page does
    api.post(f"/api/jarvis/session/{sid}/heartbeat", json={"seconds": 3, "ended": True, "end_reason": "limit"}, headers=h)
    with Session(engine) as s:
        assert s.get(JarvisSession, sid).end_reason == "limit"


def test_the_server_watches_the_call_and_counts_usage_from_openai(api, monkeypatch):
    """LabBox's own connection to the call (a local stand-in for OpenAI's sideband): usage arrives from the server's
    side, the limit is enforced there, and the call is hung up even if the page never reports."""
    import asyncio

    import websockets

    calls = []

    async def fake_hangup(call_id):
        calls.append(call_id)

    monkeypatch.setattr(jarvis, "hangup", fake_hangup)
    monkeypatch.setattr(jarvis, "GOODBYE_SECONDS", 0)
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    usage = {"input_token_details": {"audio_tokens": 2000}, "output_token_details": {"audio_tokens": 1000}}

    async def openai(ws):
        await ws.send(json.dumps({"type": "response.done", "response": {"id": "resp_a", "usage": usage}}))
        await ws.send(json.dumps({"type": "conversation.item.input_audio_transcription.completed", "item_id": "item_1",
                                  "usage": {"type": "duration", "seconds": 60}}))
        await asyncio.sleep(0.3)
        with Session(engine) as s:  # the conversation runs out of minutes
            js = s.get(JarvisSession, sid)
            js.max_seconds = 0
            s.add(js)
            s.commit()
        await asyncio.sleep(8)

    async def run():
        server = await websockets.serve(openai, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        await jarvis.watch_call(sid, "rtc_watch", url=f"ws://127.0.0.1:{port}/?call_id={{call_id}}")
        server.close()

    asyncio.run(run())
    with Session(engine) as s:
        js = s.get(JarvisSession, sid)
        expected = (2000 * 10 + 1000 * 20) / 1e6 + 1 * jarvis.get_settings().JARVIS_PRICE_TRANSCRIBE_MINUTE
        assert js.usage_source == "server" and abs(js.cost_usd - expected) < 1e-9
        assert js.ended_at is not None and js.end_reason == "limit" and calls == ["rtc_watch"]


def test_his_memory_note_is_kept_without_labels_and_an_empty_one_is_not(api):
    h, uid = signup(api, plan="pro")
    sid = start(api, h).json()["session_id"]
    api.post(f"/api/jarvis/session/{sid}/heartbeat", headers=h, json={"seconds": 2, "ended": True, "summary": "Note for memory: Worked on loops."})
    other = start(api, h).json()["session_id"]
    api.post(f"/api/jarvis/session/{other}/heartbeat", headers=h, json={"seconds": 2, "ended": True, "summary": "Nothing to note."})
    with Session(engine) as s:
        assert s.get(JarvisSession, sid).summary == "Worked on loops."
        assert s.get(JarvisSession, other).summary is None
