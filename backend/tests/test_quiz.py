"""Live quiz battles (owner, 6 December; app/quiz.py). Time is passed in, so a whole battle runs in a moment."""
import json
import random
from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import quiz
from app.config import get_settings
from app.db import engine, init_db
from app.labs import init_labs
from app.main import app
from app.models import User, XpEvent

T0 = datetime(2026, 12, 7, 6, 0, 0)


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    quiz._pool = None
    return TestClient(app)


def user(name: str = "qz") -> User:
    with Session(engine) as s:
        u = User(username=f"{name}_{random.randint(0, 10**9)}_x", password_hash="x")
        s.add(u)
        s.commit()
        s.refresh(u)
        return u


def right_choice(room_code: str, index: int) -> int:
    with Session(engine) as s:
        qids = json.loads(quiz.by_code(s, room_code).questions_json)
    return quiz._step(qids[index])[1].predict.answer


def test_the_pool_holds_self_contained_questions_by_course_track_and_mixed(client):
    p = quiz.pool()
    assert len(p["mixed"]) > 1000 and len(p["ai"]) > 100 and len(p["python-basics"]) >= quiz.MIN_POOL
    for qid, step in p["mixed"]:
        assert step.type == "predict" and 2 <= len(step.predict.options) <= 4
        assert not quiz.LEANS_ON_LESSON.search(step.predict.question)
        words = " ".join([step.predict.question, *(o.text for o in step.predict.options)]).split()
        assert len(words) <= quiz.MAX_WORDS  # it can be read before the time is up
    ids = {t.id for t in quiz.topics()}
    assert {"mixed", "ai", "languages", "python-basics"} <= ids


def test_questions_that_need_their_lesson_stay_out_of_battles(client):
    """Somebody who had not read the lessons judged every question (labs/.quiz-not-alone.json); a new or reworded one counts as fit until
    it is judged (tools/authoring/quiz_alone.py prints those)."""
    said = quiz.judged()
    assert len(said["not_alone"]) > 100 and said["not_alone"] <= said["judged"]
    asked = {quiz.question_mark(step.predict) for _, step in quiz.pool()["mixed"]}
    assert not asked & said["not_alone"]
    assert len(asked - said["judged"]) < 60, "many questions are new: let somebody judge them (tools/authoring/quiz_alone.py)"
    _, step = quiz.pool()["mixed"][0]
    assert quiz.usable(step, set()) and not quiz.usable(step, {quiz.question_mark(step.predict)})


def test_a_private_battle_from_lobby_to_the_end(client):
    host, guest = user("host"), user("guest")
    with Session(engine) as s:
        room = quiz.create(s, s.get(User, host.id), "python-basics", "Host One", now=T0)
        code = room.code
        assert len(code) == 6 and len(json.loads(room.questions_json)) == quiz.ROUNDS
        quiz.join(s, s.get(User, guest.id), code, "Guest Two", now=T0)
        st = quiz.state(s, s.get(User, host.id), code, now=T0)
        assert st.phase == "waiting" and st.host and st.starts_in is None and len(st.players) == 2
        with pytest.raises(HTTPException) as e:
            quiz.start(s, s.get(User, guest.id), code, now=T0)
        assert e.value.status_code == 403  # only the host starts a private room
        quiz.start(s, s.get(User, host.id), code, now=T0)  # starts 3 s later
        start = T0 + timedelta(seconds=3)
        # Question 1: the host answers right at once, the guest wrong.
        at = start + timedelta(seconds=1)
        st = quiz.state(s, s.get(User, guest.id), code, now=at)
        assert st.phase == "question" and st.index == 0 and st.answer is None and st.question.options
        good = right_choice(code, 0)
        quiz.answer(s, s.get(User, host.id), code, 0, good, now=at)
        quiz.answer(s, s.get(User, guest.id), code, 0, (good + 1) % len(st.question.options), now=at)
        with pytest.raises(HTTPException):
            quiz.answer(s, s.get(User, host.id), code, 0, good, now=at)  # once
        st = quiz.state(s, s.get(User, host.id), code, now=at)
        assert all(p.score == 0 for p in st.players)  # no scores move until the reveal
        reveal = start + timedelta(seconds=quiz.QUESTION_SECONDS + 1)
        st = quiz.state(s, s.get(User, host.id), code, now=reveal)
        assert st.phase == "reveal" and st.answer == good and st.right_now == 1
        top = st.players[0]
        assert top.me and 900 < top.score <= 1000  # fast: close to 1000
        with pytest.raises(HTTPException):
            quiz.answer(s, s.get(User, guest.id), code, 0, good, now=reveal)  # time is up
        # The end: XP for playing (both) and for winning (the host), once a day.
        end = start + timedelta(seconds=quiz.SLOT * quiz.ROUNDS + 1)
        assert quiz.state(s, s.get(User, host.id), code, now=end).phase == "done"
    with Session(engine) as s:
        refs = {(e.user_id, e.ref.split(":")[0]) for e in s.exec(select(XpEvent).where(XpEvent.kind == "quiz",
                                                                                         XpEvent.user_id.in_([host.id, guest.id]))).all()}
    assert (host.id, "quiz") in refs and (host.id, "quiz-win") in refs
    with Session(engine) as s:
        assert quiz.state(s, s.get(User, guest.id), code, now=end).xp == 10  # played, did not win
        assert quiz.state(s, s.get(User, guest.id), code, now=end).xp == 0  # and only once


def test_a_quick_match_fills_one_room_and_starts_by_itself(client):
    a, b, c = user("qa"), user("qb"), user("qc")
    topic = "rag-vector-databases"
    with Session(engine) as s:
        r1 = quiz.quick(s, s.get(User, a.id), topic, None, now=T0 + timedelta(days=1))
        assert r1.started_at is None  # alone: waits
        r2 = quiz.quick(s, s.get(User, b.id), topic, None, now=T0 + timedelta(days=1, seconds=5))
        assert r2.code == r1.code
        s.refresh(r2)
        assert r2.started_at == T0 + timedelta(days=1, seconds=5 + quiz.START_DELAY)
        r3 = quiz.quick(s, s.get(User, c.id), topic, None, now=T0 + timedelta(days=1, seconds=10))
        assert r3.code == r1.code  # still filling
        late = user("ql")
        r4 = quiz.quick(s, s.get(User, late.id), topic, None, now=T0 + timedelta(days=1, seconds=60))
        assert r4.code != r1.code  # that one has started: a new room


def test_strangers_need_the_code_and_names_are_plain(client):
    host, other = user("qh"), user("qo")
    with Session(engine) as s:
        code = quiz.create(s, s.get(User, host.id), "mixed", None, now=T0).code
        with pytest.raises(HTTPException) as e:
            quiz.state(s, s.get(User, other.id), code, now=T0)
        assert e.value.status_code == 403
        with pytest.raises(HTTPException) as e:
            quiz.join(s, s.get(User, other.id), code, "<b>x</b>", now=T0)
        assert e.value.status_code == 422
        with pytest.raises(HTTPException):
            quiz.create(s, s.get(User, host.id), "no-such-topic", None, now=T0)


def test_the_api(client):
    r = client.post("/api/auth/signup", json={"username": f"qzapi{random.randint(0, 10**6)}x", "password": "secret123"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    client.cookies.clear()
    assert client.get("/api/quiz/topics").status_code == 200  # visitors see the topics (owner, 8 December)
    assert client.post("/api/quiz/rooms", json={"topic": "mixed"}).status_code == 401  # but cannot play
    assert any(t["id"] == "mixed" for t in client.get("/api/quiz/topics", headers=h).json())
    code = client.post("/api/quiz/rooms", headers=h, json={"topic": "mixed"}).json()["code"]
    st = client.get(f"/api/quiz/rooms/{code}", headers=h).json()
    assert st["phase"] == "waiting" and st["host"] and st["total"] == quiz.ROUNDS
    assert client.post(f"/api/quiz/rooms/{code}/start", headers=h).status_code == 200
