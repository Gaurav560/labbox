"""Feedback and support (owner, 1 December): anyone sends; admins read and close."""
import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import shared
from app.db import engine
from app.main import app
from app.models import ContactMessage, User


def _signup(c: TestClient) -> tuple[dict, int]:
    b = c.post("/api/auth/signup", json={"username": f"ct{uuid.uuid4().hex[:8]}", "password": "secret123"}).json()
    return {"Authorization": f"Bearer {b['token']}"}, b["user"]["id"]


def test_a_visitor_needs_an_email_a_learner_does_not_and_admins_see_and_close_them():
    shared.forget_hits()
    with TestClient(app) as c:
        r = c.post("/api/contact", json={"kind": "support", "message": "My lab will not start."})
        assert r.status_code == 422 and "email" in r.json()["detail"]
        r = c.post("/api/contact", json={"kind": "support", "message": "My lab will not start.", "email": "a@example.org", "topic": "lab"})
        assert r.status_code == 200
        h, uid = _signup(c)
        r = c.post("/api/contact", headers=h, json={"kind": "feedback", "message": "Love the hero.", "topic": "5", "page": "/"})
        assert r.status_code == 200
        fid = r.json()["id"]
        assert c.get("/api/admin/messages", headers=h).status_code == 403  # learners cannot read them
        admin_h, admin_id = _signup(c)
        with Session(engine) as s:
            a = s.get(User, admin_id); a.is_admin = True; s.add(a); s.commit()
        try:
            rows = c.get("/api/admin/messages", headers=admin_h).json()
            mine = next(m for m in rows if m["id"] == fid)
            assert mine["kind"] == "feedback" and mine["topic"] == "5" and mine["username"].startswith("ct")
            assert c.put(f"/api/admin/messages/{fid}", headers=admin_h, json={"status": "closed"}).status_code == 200
            assert all(m["id"] != fid for m in c.get("/api/admin/messages", headers=admin_h).json())
            assert any(m["id"] == fid for m in c.get("/api/admin/messages?status=closed", headers=admin_h).json())
        finally:
            with Session(engine) as s:
                a = s.get(User, admin_id); a.is_admin = False; s.add(a); s.commit()
                for m in s.exec(select(ContactMessage).where(ContactMessage.message.in_(["My lab will not start.", "Love the hero."]))).all():
                    s.delete(m)
                s.commit()


def test_messages_are_rate_limited_per_address():
    shared.forget_hits()
    with TestClient(app) as c:
        codes = [c.post("/api/contact", json={"kind": "feedback", "message": "hello there", "email": "b@example.org"}).status_code for _ in range(11)]
        assert codes[:10] == [200] * 10 and codes[10] == 429
        with Session(engine) as s:
            for m in s.exec(select(ContactMessage).where(ContactMessage.email == "b@example.org")).all():
                s.delete(m)
            s.commit()
