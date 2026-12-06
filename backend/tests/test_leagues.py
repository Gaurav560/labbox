"""Weekly leagues, rivals and the feed (owner, 6 December; app/leagues.py). Weeks are in 2032 so only this file's
learners are in them; the tests run in date order (results of a week are written once, oldest first)."""
import random
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import engagement, leaderboard, leagues
from app.config import get_settings
from app.db import engine, init_db
from app.labs import init_labs
from app.main import app
from app.models import LeagueRival, LeagueWeek, User, XpEvent


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    leaderboard.clear_cache()
    return TestClient(app)


def learner(display: str | None = None, show: bool = False) -> int:
    with Session(engine) as s:
        u = User(username=f"lg_{random.randint(0, 10**9)}_x", password_hash="x")
        s.add(u)
        s.commit()
        s.refresh(u)
        p = engagement.get_profile(s, u.id)
        p.display_name, p.leaderboard_name = display, show
        s.add(p)
        s.commit()
        return u.id


def xp(uid: int, amount: int, day: date, hour: int = 8, kind: str = "task", lab: str = "python-basics",
       chapter: str | None = None) -> None:
    with Session(engine) as s:
        s.add(XpEvent(user_id=uid, kind=kind, amount=amount, ref=f"{kind}:{random.randint(0, 10**12)}", day=day,
                      lab_id=lab, chapter_id=chapter, created_at=datetime.combine(day, datetime.min.time()) + timedelta(hours=hour)))
        s.commit()


def monday(n: int) -> date:
    return date(2032, 1, 5) + timedelta(weeks=n)  # 5 January 2032 is a Monday


def noon(week: date, day: int = 2) -> datetime:
    return datetime.combine(week + timedelta(days=day), datetime.min.time()) + timedelta(hours=6)


def test_how_many_move():
    assert leagues.moves(4) == (3, 0) and leagues.moves(9) == (3, 0)  # a small group: top 3 up, nobody down
    assert leagues.moves(12) == (7, 0)  # nobody down below 15
    assert leagues.moves(30) == (7, 5)
    assert leagues.tier_name(1) == "Hello World" and leagues.tier_name(6) == "Mainframe"


def test_groups_hold_30_in_the_order_people_started_the_week(client):
    w = monday(0)
    ids = [learner() for _ in range(35)]
    for i, uid in enumerate(ids):
        xp(uid, 100 + i, w, hour=0)
        with Session(engine) as s:  # the first XP times: one minute apart, in this order
            e = s.exec(select(XpEvent).where(XpEvent.user_id == uid)).first()
            e.created_at = datetime.combine(w, datetime.min.time()) + timedelta(minutes=i)
            s.add(e)
            s.commit()
    with Session(engine) as s:
        g = leagues.groups(s, w)
    first, second = g[(1, 1)], g[(1, 2)]
    assert len(first) == 30 and len(second) == 5
    assert {m.user_id for m in first} == set(ids[:30]) and {m.user_id for m in second} == set(ids[30:])
    assert [m.rank for m in first] == list(range(1, 31)) and first[0].xp == 129  # ranked by XP inside the group


def test_the_top_move_up_and_a_week_off_keeps_the_league(client):
    a, b = monday(2), monday(3)
    ids = [learner() for _ in range(12)]
    for i, uid in enumerate(ids):
        xp(uid, 1000 - i * 10, a)
    with Session(engine) as s:
        assert leagues.finish_week(s, a) == 12
        assert leagues.finish_week(s, a) == 0  # once
        rows = {w.user_id: w for w in s.exec(select(LeagueWeek).where(LeagueWeek.week_start == a)).all()}
    assert [rows[u].outcome for u in ids] == ["up"] * 7 + ["stay"] * 5  # 12 in the group: nobody down
    with Session(engine) as s:
        mine = leagues.my_league(s, ids[0], now=noon(b))  # no XP this week yet
    assert mine.tier == 2 and mine.tier_name == "Script" and not mine.in_group and mine.last_week == "up"
    later = monday(5)  # skipped weeks 3 and 4: still Script
    xp(ids[0], 50, later)
    with Session(engine) as s:
        mine = leagues.my_league(s, ids[0], now=noon(later))
    assert mine.tier == 2 and mine.in_group and mine.rank == 1


def test_the_bottom_five_move_down_in_a_group_of_15_or_more(client):
    w = monday(7)
    ids = [learner() for _ in range(16)]
    with Session(engine) as s:  # all in Kernel (4) this week
        for uid in ids:
            s.add(LeagueWeek(user_id=uid, week_start=w - timedelta(weeks=1), tier=4, group_no=1, rank=1, group_size=1,
                             xp=1, outcome="stay", next_tier=4))
        s.commit()
    for i, uid in enumerate(ids):
        xp(uid, 2000 - i * 10, w)
    with Session(engine) as s:
        leagues.finish_week(s, w)
        out = {r.user_id: (r.outcome, r.next_tier) for r in s.exec(select(LeagueWeek).where(LeagueWeek.week_start == w)).all()}
    assert [out[u] for u in ids[:7]] == [("up", 5)] * 7
    assert [out[u] for u in ids[7:11]] == [("stay", 4)] * 4
    assert [out[u] for u in ids[11:]] == [("down", 3)] * 5


def test_my_league_shows_zones_and_a_rival_at_my_level(client):
    w = monday(9)
    me = learner("Me Self", show=True)
    near, far = learner("Near Rival", show=True), learner("Far Away", show=True)
    xp(near, 500, monday(8) - timedelta(days=30))  # all time: near has 500, far 5000, me 450
    xp(far, 5000, monday(8) - timedelta(days=30))
    xp(me, 450, monday(8) - timedelta(days=30))
    xp(me, 40, w)
    xp(near, 90, w)
    xp(far, 300, w)
    with Session(engine) as s:
        mine = leagues.my_league(s, me, now=noon(w))
    assert mine.in_group and mine.rank == 3 and mine.up == 3 and mine.down == 0  # a group of 3: everyone moves up
    assert [r.zone for r in mine.group] == ["up", "up", "up"]
    assert mine.rival is not None and mine.rival.name == "Near Rival" and mine.rival.gap == 50
    with Session(engine) as s:  # the rival stays for the week
        assert s.exec(select(LeagueRival).where(LeagueRival.user_id == me, LeagueRival.week_start == w)).one().rival_id == near
    assert mine.ends_at == datetime(2032, 3, 14, 18, 30)  # Monday 15 March 00:00 India time


def test_the_feed_names_only_learners_who_show_their_name(client):
    shown, hidden = learner("Priya Feed", show=True), learner("Secret Person")
    now = datetime(2032, 6, 10, 12, 0)
    for uid in (shown, hidden):
        xp(uid, 200, now.date(), hour=6, kind="lab", lab="rag-vector-databases")
        xp(uid, 50, now.date(), hour=5, kind="chapter", lab="python-basics", chapter="01-functions")
    with Session(engine) as s:
        items = leagues.feed(s, now=now)
    texts = [i.text for i in items]
    assert any(t.startswith("Priya Feed finished RAG") for t in texts)
    assert any("Priya Feed finished “" in t and "Python from zero" in t for t in texts)
    assert not any("Secret Person" in t for t in texts)


def test_the_api_needs_a_login(client):
    assert client.get("/api/league/me").status_code == 401
    assert client.get("/api/activity/feed").status_code == 401
    r = client.post("/api/auth/signup", json={"username": f"lgapi{random.randint(0, 10**6)}x", "password": "secret123"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    client.cookies.clear()
    got = client.get("/api/league/me", headers=h).json()
    assert got["tier_name"] == "Hello World" and got["in_group"] is False and len(got["tiers"]) == 6
    assert isinstance(client.get("/api/activity/feed", headers=h).json(), list)
