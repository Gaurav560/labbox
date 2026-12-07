"""Teams, the tracks board and seasons (owner, 6 December; leaderboard release 3)."""
import random
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import engagement, leaderboard, leagues, teams
from app.config import get_settings
from app.db import engine, init_db
from app.labs import init_labs
from app.main import app
from app.models import LeagueWeek, User, XpEvent


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    leaderboard.clear_cache()
    return TestClient(app)


def account(client: TestClient) -> tuple[dict, int]:
    r = client.post("/api/auth/signup", json={"username": f"tm_{random.randint(0, 10**9)}_x", "password": "secret123"})
    client.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]


def xp(uid: int, amount: int, lab: str = "python-basics", day: date | None = None) -> None:
    day = day or leaderboard.period_start("week") + timedelta(days=0)
    with Session(engine) as s:
        s.add(XpEvent(user_id=uid, kind="task", amount=amount, ref=f"t:{random.randint(0, 10**12)}", day=day, lab_id=lab,
                      created_at=datetime.utcnow()))
        s.commit()


def test_make_join_and_leave_a_team(client):
    (ha, a), (hb, _) = account(client), account(client)
    r = client.post("/api/teams", headers=ha, json={"name": "  Infosys   Pune batch "})
    assert r.status_code == 200, r.text
    team = r.json()
    assert team["name"] == "Infosys Pune batch" and len(team["code"]) == 8 and team["mine"]
    assert client.post("/api/teams", headers=ha, json={"name": "Second"}).status_code == 409  # one team each
    assert client.post("/api/teams/join", headers=hb, json={"code": "NOPE1234"}).status_code == 404
    joined = client.post("/api/teams/join", headers=hb, json={"code": team["code"].lower()}).json()
    assert joined["name"] == "Infosys Pune batch" and len(joined["members"]) == 2 and not joined["mine"]
    assert client.post("/api/teams/leave", headers=hb).json() == {"ok": True}
    assert client.get("/api/teams/me", headers=hb).json() is None
    assert client.post("/api/teams", headers=hb, json={"name": "<script>"}).status_code == 422  # names: plain text
    assert client.get("/api/teams/me").status_code == 401


def test_a_team_is_ranked_from_three_active_members_by_its_top_five(client):
    lead_h, lead = account(client)
    code = client.post("/api/teams", headers=lead_h, json={"name": f"Small {random.randint(0, 10**6)}"}).json()["code"]
    small = [lead] + [account(client)[1] for _ in range(2)]
    with Session(engine) as s:
        for uid in small[1:]:
            teams.join(s, s.get(User, uid), code)
    for uid, amount in zip(small, (9000, 8000, 7000)):
        xp(uid, amount)
    big_h, big_lead = account(client)
    big_code = client.post("/api/teams", headers=big_h, json={"name": f"Big {random.randint(0, 10**6)}"}).json()["code"]
    big = [big_lead] + [account(client)[1] for _ in range(9)]
    with Session(engine) as s:
        for uid in big[1:]:
            teams.join(s, s.get(User, uid), big_code)
    for i, uid in enumerate(big):
        xp(uid, 100 + i)  # ten members, little each
    leaderboard.clear_cache()
    rows = client.get("/api/leaderboard/teams?period=week", headers=lead_h).json()
    mine = next(r for r in rows if r["mine"])
    assert mine["score"] == 8000 and mine["active"] == 3  # three friends: their average
    other = next(r for r in rows if r["name"].startswith("Big "))
    assert other["score"] == round(sum(range(105, 110)) / 5) and mine["rank"] < other["rank"]  # top five of ten
    # Two active members only: not on the board.
    h2, two = account(client)
    code2 = client.post("/api/teams", headers=h2, json={"name": f"Pair {random.randint(0, 10**6)}"}).json()["code"]
    third = account(client)[1]
    with Session(engine) as s:
        teams.join(s, s.get(User, third), code2)
    xp(two, 500)
    xp(third, 500)
    leaderboard.clear_cache()
    assert not any(r["name"].startswith("Pair ") for r in client.get("/api/leaderboard/teams").json())


def test_each_learner_counts_for_the_track_they_studied_most_this_week(client):
    ai = [account(client)[1] for _ in range(2)]
    for uid in ai:
        xp(uid, 40000, lab="rag-vector-databases")
        xp(uid, 100, lab="python-basics")
    leaderboard.clear_cache()
    rows = client.get("/api/leaderboard/tracks").json()
    top = rows[0]
    assert top["name"] == "ai" and top["rank"] == 1 and top["active"] >= 2


def test_leagues_reset_each_season_and_leave_a_badge(client):
    with Session(engine) as s:
        u = User(username=f"season_{random.randint(0, 10**9)}_x", password_hash="x")
        s.add(u)
        s.commit()
        s.refresh(u)
        engagement.get_profile(s, u.id)
        # Season 1: climbed to Kernel (tier 4) by the last week of February 2027.
        s.add(LeagueWeek(user_id=u.id, week_start=date(2027, 2, 15), tier=3, group_no=1, rank=1, group_size=9, xp=900,
                         outcome="up", next_tier=4))
        s.commit()
        assert leagues.tiers_for(s, date(2027, 2, 22), [u.id])[u.id] == 4  # still season 1: Kernel
        assert leagues.tiers_for(s, date(2027, 3, 1), [u.id])[u.id] == 1  # season 2: Hello World again
        got = leagues.badges(s, u.id, now=datetime(2027, 3, 3, 6))
    assert [(b.season, b.tier_name) for b in got] == [(1, "Kernel")]
    assert got[0].label == "Season 1 (Dec 2026 to Feb 2027)"
    assert leagues.badges(Session(engine), u.id, now=datetime(2027, 2, 20, 6)) == []  # season 1 not over yet
