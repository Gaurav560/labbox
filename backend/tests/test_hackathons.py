"""Hackathons (owner, 9 December; app/hackathons.py): admins make events; anyone joins solo or in a team; problems open
to entrants while live, free; solves count from the check history inside the window; XP and badges at the end."""
import json
import random
from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import hackathons
from app.config import get_settings
from app.db import engine
from app.labs import get_lab
from app.models import CheckRun, Hackathon, User, XpEvent, utcnow

LAB = "challenges"


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


def signup(api: TestClient, admin: bool = False) -> tuple[dict, int]:
    r = api.post("/api/auth/signup", json={"username": f"hk{random.randint(0, 10**8)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    api.cookies.clear()
    uid = r.json()["user"]["id"]
    with Session(engine) as s:
        u = s.get(User, uid)
        u.plan, u.pro_until, u.is_admin = "free", None, admin
        s.add(u)
        s.commit()
    return {"Authorization": f"Bearer {r.json()['token']}"}, uid


@pytest.fixture
def admin(api) -> Iterator[dict]:
    h, uid = signup(api, admin=True)
    yield h
    with Session(engine) as s:  # never leave a test account as admin
        u = s.get(User, uid)
        u.is_admin = False
        s.add(u)
        s.commit()


def make(api, admin, start_in: timedelta, length: timedelta, chapters=None) -> dict:
    lab = get_lab(LAB)
    chs = chapters or [lab.chapters[2].id, lab.chapters[3].id]
    start = utcnow() + start_in
    r = api.post("/api/hackathons", headers=admin, json={"slug": f"hk-{random.randint(0, 10**8)}", "title": "Night sprint",
                 "lab_id": LAB, "chapters": chs, "starts_at": start.isoformat(), "ends_at": (start + length).isoformat()})
    assert r.status_code == 200, r.text
    return r.json()


def solve(uid: int, chapter: str, task: str, at) -> None:
    with Session(engine) as s:
        s.add(CheckRun(user_id=uid, lab_id=LAB, chapter_id=chapter, passed_count=1, total_count=1,
                       results_json=json.dumps([{"task": task, "passed": True}]), output_tail="", duration_ms=10, created_at=at))
        s.commit()


def test_only_admins_make_events(api):
    h, _ = signup(api)
    r = api.post("/api/hackathons", headers=h, json={"slug": "nope-1", "title": "x", "lab_id": LAB, "chapters": [],
                 "starts_at": utcnow().isoformat(), "ends_at": utcnow().isoformat()})
    assert r.status_code == 403


def test_problems_stay_hidden_until_the_start(api, admin):
    ev = make(api, admin, timedelta(hours=1), timedelta(hours=2))
    got = api.get(f"/api/hackathons/{ev['slug']}").json()
    assert got["state"] == "upcoming" and got["problems"][0]["title"] == "Problem 1" and got["problems"][0]["link"] is None
    assert any(e["slug"] == ev["slug"] for e in api.get("/api/hackathons").json())


def test_joining_opens_the_problems_free_while_live(api, admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "PAYWALL", True)
    ev = make(api, admin, timedelta(minutes=-5), timedelta(hours=2))
    h, _ = signup(api)
    problem = ev["problems"][0]["chapter_id"]
    assert api.get(f"/api/labs/{LAB}/chapters/{problem}", headers=h).status_code == 402
    joined = api.post(f"/api/hackathons/{ev['slug']}/join", headers=h, json={}).json()
    assert joined["joined"] and joined["problems"][0]["link"].startswith(f"/labs/{LAB}?chapter=")
    assert api.get(f"/api/labs/{LAB}/chapters/{problem}", headers=h).status_code == 200


def test_teams_join_with_a_code_and_fill_up(api, admin):
    ev = make(api, admin, timedelta(minutes=-5), timedelta(hours=2))
    h1, _ = signup(api)
    made = api.post(f"/api/hackathons/{ev['slug']}/join", headers=h1, json={"team_name": "Night owls"}).json()
    code = made["team_code"]
    assert made["team_name"] == "Night owls" and len(code) == 6
    for _ in range(2):
        hx, _ = signup(api)
        assert api.post(f"/api/hackathons/{ev['slug']}/join", headers=hx, json={"team_code": code}).status_code == 200
    h4, _ = signup(api)
    assert api.post(f"/api/hackathons/{ev['slug']}/join", headers=h4, json={"team_code": code}).status_code == 409
    assert api.post(f"/api/hackathons/{ev['slug']}/join", headers=h4, json={"team_code": "ZZZZZZ"}).status_code == 404


def test_solves_inside_the_window_score_and_teams_take_the_union(api, admin):
    ev = make(api, admin, timedelta(minutes=-30), timedelta(hours=2))
    lab = get_lab(LAB)
    c1, c2 = ev["problems"][0]["chapter_id"], ev["problems"][1]["chapter_id"]
    t1, t2 = lab.chapter(c1).tasks[0].id, lab.chapter(c2).tasks[0].id
    with Session(engine) as s:
        start = s.exec(__import__("sqlmodel").select(Hackathon).where(Hackathon.slug == ev["slug"])).one().starts_at
    ha, a = signup(api)
    hb, b = signup(api)
    hc, c = signup(api)
    team = api.post(f"/api/hackathons/{ev['slug']}/join", headers=ha, json={"team_name": "Pair"}).json()["team_code"]
    api.post(f"/api/hackathons/{ev['slug']}/join", headers=hb, json={"team_code": team})
    api.post(f"/api/hackathons/{ev['slug']}/join", headers=hc, json={})
    solve(a, c1, t1, start + timedelta(minutes=5))
    solve(b, c2, t2, start + timedelta(minutes=10))
    solve(c, c1, t1, start - timedelta(minutes=10))  # before the start: does not count
    solve(c, c2, t2, start + timedelta(minutes=20))
    rows = api.get(f"/api/hackathons/{ev['slug']}", headers=hc).json()["standings"]
    assert rows[0]["name"] == "Pair" and rows[0]["points"] == 200 and rows[0]["minutes"] == 15 and rows[0]["members"] == 2
    assert rows[1]["points"] == 100 and rows[1]["me"] is True


def test_the_end_pays_xp_once_and_gives_badges(api, admin):
    ev = make(api, admin, timedelta(hours=-3), timedelta(hours=2))  # ended an hour ago
    lab = get_lab(LAB)
    c1 = ev["problems"][0]["chapter_id"]
    t1 = lab.chapter(c1).tasks[0].id
    hw, w = signup(api)
    with Session(engine) as s:
        hk = s.exec(__import__("sqlmodel").select(Hackathon).where(Hackathon.slug == ev["slug"])).one()
        from app.models import HackathonEntry
        s.add(HackathonEntry(hackathon_id=hk.id, user_id=w))  # joined while it ran
        s.commit()
        start = hk.starts_at
    solve(w, c1, t1, start + timedelta(minutes=7))
    api.get(f"/api/hackathons/{ev['slug']}")
    api.get(f"/api/hackathons/{ev['slug']}")  # settling twice pays once
    with Session(engine) as s:
        refs = [e.ref for e in s.exec(__import__("sqlmodel").select(XpEvent).where(XpEvent.user_id == w, XpEvent.kind == "hackathon")).all()]
    assert sorted(refs) == sorted([f"hackathon:{hk.id}:joined", f"hackathon:{hk.id}:place"])
    badges = api.get("/api/hackathons/badges/me", headers=hw).json()
    assert badges[0]["slug"] == ev["slug"] and badges[0]["place"] == 1
    assert api.post(f"/api/hackathons/{ev['slug']}/join", headers=hw, json={}).status_code == 409
    assert hackathons.state(hk) == "ended"
