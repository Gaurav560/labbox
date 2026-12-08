"""Challenges (owner, 6 December; app/challenges.py, labs/challenges)."""
import random
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import challenges, engagement, leaderboard
from app.config import get_settings
from app.db import engine, init_db
from app.labs import get_lab, init_labs
from app.main import app
from app.models import ChapterProgress, TaskProgress, User


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    leaderboard.clear_cache()
    return TestClient(app)


def counts() -> tuple[int, int]:
    """Dailies and weeklies in the lab (14 on 6 December, 26 since 9 December: tests follow the lab)."""
    ids = [c.id for c in get_lab("challenges").chapters]
    return sum(i.startswith("d") for i in ids), sum(i.startswith("w") for i in ids)


def test_the_lab_holds_daily_and_weekly_challenges(client):
    lab = get_lab("challenges")
    daily, weekly = counts()
    assert daily >= 10 and weekly >= 4
    assert not lab.listed and lab.reveal == "all" and all(len(c.tasks) == 1 for c in lab.chapters)


def test_a_new_daily_each_day_and_a_new_weekly_each_week(client):
    monday = datetime(2026, 12, 7, 6, 0)  # 11:30 India time
    d0, w0 = challenges.scheduled(monday)
    d1, w1 = challenges.scheduled(monday + timedelta(days=1))
    assert d0 == "d01-run-length" and d1 == "d02-balanced" and w0 == w1 == "w01-spares"
    assert challenges.scheduled(monday + timedelta(days=7))[1] == "w02-next-train"
    assert challenges.scheduled(monday + timedelta(days=counts()[0]))[0] == "d01-run-length"  # every daily, then round again
    late = datetime(2026, 12, 7, 19, 0)  # 00:30 on Tuesday in India
    assert challenges.scheduled(late)[0] == "d02-balanced"


def test_the_board_ranks_the_fastest_solves_from_opening_the_challenge(client):
    def solver(display: str, seconds: int, show: bool = True) -> int:
        with Session(engine) as s:
            u = User(username=f"ch_{random.randint(0, 10**9)}_x", password_hash="x")
            s.add(u)
            s.commit()
            s.refresh(u)
            p = engagement.get_profile(s, u.id)
            p.display_name, p.leaderboard_name = display, show
            s.add(p)
            began = datetime(2026, 12, 8, 4, 0)
            s.add(ChapterProgress(user_id=u.id, lab_id="challenges", chapter_id="d03-roman", started_at=began))
            s.add(TaskProgress(user_id=u.id, lab_id="challenges", task_id="to_roman", chapter_id="d03-roman", passed=True,
                               first_passed_at=began + timedelta(seconds=seconds)))
            s.commit()
            return u.id
    slow = solver("Slow Solver", 900)
    fast = solver("Quick Solver", 240)
    solver("Hidden Solver", 300, show=False)
    with Session(engine) as s:
        top, mine, n = challenges.board(s, "d03-roman", viewer=slow)
    names = [r.name for r in top]
    assert names.index("Quick Solver") < names.index(leaderboard.HIDDEN_NAME) < names.index("Slow Solver")
    assert mine is not None and mine.me and mine.seconds == 900 and n >= 3
    assert fast


def test_the_api(client):
    got = client.get("/api/challenges").json()
    assert got["daily"]["kind"] == "daily" and got["weekly"]["kind"] == "weekly" and len(got["archive"]) == sum(counts())
    assert got["daily"]["solved"] is False
