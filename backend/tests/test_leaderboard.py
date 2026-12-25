"""The leaderboards (owner, 6 December; app/leaderboard.py). Events are dated in a far-off week of 2031 so that only
this file's learners are on those boards."""
import random
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import engagement, leaderboard, progress
from app.config import get_settings
from app.db import engine, init_db
from app.labs import init_labs
from app.main import app
from app.models import TaskProgress, User, UserIdentity, XpEvent

MONDAY = date(2031, 3, 3)  # a Monday
NOW = datetime(2031, 3, 6, 6, 0)  # Thursday that week, 11:30 India time (naive UTC, as the app stores times)


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    leaderboard.clear_cache()
    return TestClient(app)


def learner(name: str | None = None, *, admin: bool = False, linked: bool = False, show: bool = False,
            display: str | None = None) -> int:
    with Session(engine) as s:
        u = User(username=name or f"lb_{random.randint(0, 10**9)}_x", password_hash="x", is_admin=admin)
        s.add(u)
        s.commit()
        s.refresh(u)
        if linked:
            s.add(UserIdentity(user_id=u.id, provider="github", subject=f"gh{u.id}", email=None))
        p = engagement.get_profile(s, u.id)
        p.leaderboard_name, p.display_name = show, display
        s.add(p)
        s.commit()
        return u.id


def xp(uid: int, amount: int, day: date, kind: str = "task", at: datetime | None = None, lab: str = "python-basics") -> None:
    with Session(engine) as s:
        s.add(XpEvent(user_id=uid, kind=kind, amount=amount, ref=f"{kind}:{random.randint(0, 10**12)}", day=day,
                      lab_id=lab, created_at=at or datetime.combine(day, datetime.min.time()) + timedelta(hours=8)))
        s.commit()


def test_this_week_starts_on_monday_india_time_and_ties_go_to_whoever_got_there_first(client):
    a, b, c = (learner(show=True, display=n) for n in ("Asha W", "Bala W", "Chitra W"))
    xp(a, 5000, MONDAY, at=datetime(2031, 3, 4, 10))
    xp(b, 5000, MONDAY, at=datetime(2031, 3, 4, 9))  # the same XP, reached an hour earlier
    xp(c, 9000, MONDAY - timedelta(days=1))  # Sunday: last week
    with Session(engine) as s:
        week = leaderboard.overall(s, "week", now=NOW)
        names = [r.name for r in week.rows]
        assert names.index("Bala W") < names.index("Asha W") and "Chitra W" not in names
        assert week.starts == MONDAY
        assert "Chitra W" in [r.name for r in leaderboard.overall(s, "month", now=NOW).rows]


def test_names_are_opt_in_and_admins_guests_and_test_accounts_are_left_out(client):
    shown = learner(show=True, display="Deepa Shown")
    hidden = learner(display="Esha Hidden")
    boss = learner(admin=True, show=True, display="The Admin")
    guest = learner(f"guest-{random.randint(0, 10**9)}", show=True)
    test_like = learner(f"e2e{random.randint(10**6, 10**7)}", show=True)
    real_like = learner(f"rahul{random.randint(10**6, 10**7)}", linked=True, show=True)  # looks like a test name, signed in with GitHub
    for uid in (shown, hidden, boss, guest, test_like, real_like):
        xp(uid, 7000 + uid % 100, MONDAY + timedelta(days=1))
    with Session(engine) as s:
        rows = leaderboard.overall(s, "week", now=NOW).rows
        names = [r.name for r in rows]
        assert "Deepa Shown" in names and "Esha Hidden" not in names and leaderboard.HIDDEN_NAME in names
        assert "The Admin" not in names
        users = {u.id: u.username for u in s.query(User).filter(User.id.in_([guest, test_like, real_like])).all()}
        assert users[guest] not in names and users[test_like] not in names and users[real_like] in names


def test_my_own_row_shows_even_outside_the_top(client, monkeypatch):
    monkeypatch.setattr(leaderboard, "TOP", 2)
    ids = [learner(show=True, display=f"Top {i}") for i in range(3)]
    me = learner()
    for i, uid in enumerate(ids):
        xp(uid, 20000 - i, MONDAY + timedelta(days=2))
    xp(me, 10, MONDAY + timedelta(days=2))
    with Session(engine) as s:
        board = leaderboard.overall(s, "week", viewer=me, now=NOW)
    assert len(board.rows) == 2 and board.me is not None and board.me.me and board.me.rank > 2
    assert board.me.name == leaderboard.HIDDEN_NAME  # not opted in: hidden from others, the page says "You"


def test_columns_count_tasks_labs_and_the_current_streak(client):
    uid = learner(show=True, display="Farah Cols")
    for d in range(4):  # Monday to Thursday, 20 XP or more each day
        xp(uid, 25, MONDAY + timedelta(days=d))
    xp(uid, 200, MONDAY + timedelta(days=3), kind="lab")
    xp(uid, 50, MONDAY + timedelta(days=3), kind="chapter")
    with Session(engine) as s:
        row = next(r for r in leaderboard.overall(s, "week", now=NOW).rows if r.name == "Farah Cols")
    assert (row.xp, row.tasks, row.labs, row.streak) == (350, 4, 1, 4)


def test_a_failed_check_counts_only_against_the_task_being_worked_on(client):
    uid = learner()
    with Session(engine) as s:
        progress.record_check(s, uid, "python-basics", "01-functions", {"greet": False, "add": False, "is_even": False})
        progress.record_check(s, uid, "python-basics", "01-functions", {"greet": True, "add": False, "is_even": False})
        progress.record_check(s, uid, "python-basics", "01-functions", {"greet": True, "add": True, "is_even": True})
        got = {t: s.get(TaskProgress, {"user_id": uid, "lab_id": "python-basics", "task_id": t}).failed_checks
               for t in ("greet", "add", "is_even")}
    assert got == {"greet": 1, "add": 1, "is_even": 0}


def test_the_accuracy_board_ranks_first_try_solves_with_a_minimum(client):
    def solved(uid: int, n: int, first_try: int) -> None:
        with Session(engine) as s:
            for i in range(n):
                s.add(TaskProgress(user_id=uid, lab_id="acc-lab", task_id=f"t{uid}-{i}", chapter_id="c", passed=True,
                                   hints_used=0 if i < first_try else 1, failed_checks=0,
                                   first_passed_at=datetime(2031, 3, 4, 12)))
            s.commit()
    careful, quick, few = (learner(show=True, display=n) for n in ("Gita Careful", "Hari Quick", "Indu Few"))
    solved(careful, 6, 6)  # 100%
    solved(quick, 12, 9)  # 75%
    solved(few, 3, 3)  # under the week's minimum of 5
    with Session(engine) as s:
        board = leaderboard.accuracy(s, "week", now=NOW)
    names = [r.name for r in board.rows]
    assert names.index("Gita Careful") < names.index("Hari Quick") and "Indu Few" not in names
    gita = board.rows[names.index("Gita Careful")]
    assert (gita.first_try, gita.solved, gita.accuracy) == (6, 6, 100) and board.min_solved == 5
    # An empty board says how many tasks it takes, too: the page told learners "Pass a task and you are first" (25 December).
    for period, least in leaderboard.MIN_SOLVED.items():
        with Session(engine) as s:
            empty = leaderboard.accuracy(s, period, now=datetime(2050, 1, 5, 12) if period != "all" else NOW)
        assert empty.min_solved == least


def test_course_boards_most_this_month_and_fastest_to_finish(client):
    slow, fast = learner(show=True, display="Jaya Slow"), learner(show=True, display="Kiran Fast")
    lab = f"course-{random.randint(0, 10**6)}"
    xp(slow, 20, MONDAY, at=datetime(2031, 3, 1, 8), lab=lab)
    xp(slow, 200, MONDAY + timedelta(days=2), kind="lab", at=datetime(2031, 3, 5, 8), lab=lab)  # 96 hours
    xp(fast, 20, MONDAY, at=datetime(2031, 3, 4, 8), lab=lab)
    xp(fast, 200, MONDAY + timedelta(days=1), kind="lab", at=datetime(2031, 3, 4, 20), lab=lab)  # 12 hours
    with Session(engine) as s:
        boards = leaderboard.course(s, lab, now=NOW)
    assert [r.name for r in boards.fastest.rows] == ["Kiran Fast", "Jaya Slow"] and boards.fastest.rows[0].hours == 12.0
    assert {r.name for r in boards.month.rows} == {"Kiran Fast", "Jaya Slow"}


def test_the_api_is_public_and_the_name_switch_needs_a_login(client):
    assert client.get("/api/leaderboard?period=week").status_code == 200
    assert client.get("/api/leaderboard?kind=accuracy&period=month").status_code == 200
    assert client.get("/api/courses/python-basics/leaderboard").status_code == 200
    assert client.get("/api/courses/no-such-lab/leaderboard").status_code == 404
    assert client.put("/api/me/leaderboard", json={"show_name": True}).status_code == 401
    r = client.post("/api/auth/signup", json={"username": f"lbapi{random.randint(0, 10**6)}x", "password": "secret123"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    client.cookies.clear()
    assert client.get("/api/me/leaderboard", headers=h).json() == {"show_name": False}  # off by default
    assert client.put("/api/me/leaderboard", headers=h, json={"show_name": True}).json() == {"show_name": True}
    assert client.get("/api/me/leaderboard", headers=h).json() == {"show_name": True}
