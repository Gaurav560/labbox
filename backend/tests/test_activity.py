"""Time on LabBox (owner, 2 December): one minute per signal, at most once a minute; admins see today, 7 days, all;
visitors' Jarvis identities are neither counted nor listed."""
import uuid
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import activity
from app.db import engine
from app.main import app
from app.models import LearnerActivity, User


def _signup(c: TestClient) -> tuple[dict, int]:
    b = c.post("/api/auth/signup", json={"username": f"ac{uuid.uuid4().hex[:8]}", "password": "secret123"}).json()
    return {"Authorization": f"Bearer {b['token']}"}, b["user"]["id"]


def test_minutes_add_up_once_a_minute_and_days_are_indian_time():
    with TestClient(app) as c:
        _, uid = _signup(c)
    t = datetime(2026, 12, 2, 18, 20)  # 23:50 in India
    with Session(engine) as s:
        assert activity.ping(s, uid, t)
        assert not activity.ping(s, uid, t + timedelta(seconds=20))  # a second tab, the same minute
        assert activity.ping(s, uid, t + timedelta(seconds=60))
        assert activity.ping(s, uid, t + timedelta(minutes=15))  # 00:05 in India: a new day
        rows = s.exec(select(LearnerActivity).where(LearnerActivity.user_id == uid).order_by(LearnerActivity.day)).all()
        assert [(str(r.day), r.seconds) for r in rows] == [("2026-12-02", 120), ("2026-12-03", 60)]
        # today, the last 7 days, all time
        assert activity.totals(s, [uid], t + timedelta(minutes=15))[uid] == (60, 180, 180)
        assert activity.totals(s, [uid], t + timedelta(days=9))[uid] == (0, 0, 180)


def test_the_endpoint_counts_learners_and_admins_see_the_time_but_not_visitors():
    with TestClient(app) as c:
        h, uid = _signup(c)
        c.cookies.clear()  # a visitor: no login cookie either (the client kept the one signup set)
        assert c.post("/api/me/active").status_code == 401  # no account, no count
        assert c.post("/api/me/active", headers=h).json() == {"counted": True}
        assert c.post("/api/me/active", headers=h).json() == {"counted": False}  # again within the minute
        admin_h, admin_id = _signup(c)
        guest = f"guest-{uuid.uuid4().hex[:12]}"
        with Session(engine) as s:
            a = s.get(User, admin_id); a.is_admin = True; s.add(a)
            s.add(User(username=guest, password_hash="!")); s.commit()
        try:
            rows = c.get("/api/admin/learners", headers=admin_h).json()
            me = next(r for r in rows if r["id"] == uid)
            assert (me["active_today"], me["active_week"], me["active_total"]) == (60, 60, 60)
            assert all(not r["username"].startswith("guest-") for r in rows)
            assert c.get("/api/admin/learners?q=guest", headers=admin_h).json() == []
        finally:
            with Session(engine) as s:
                a = s.get(User, admin_id); a.is_admin = False; s.add(a)
                g = s.exec(select(User).where(User.username == guest)).one(); s.delete(g); s.commit()
