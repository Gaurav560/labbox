"""The admin page's OpenAI credit and usage (owner, 9 December): spend by feature, the credit left, learners now."""
import random
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import ai_usage
from app.db import engine
from app.jarvis_live.usage import GUEST_PREFIX
from app.models import JarvisSession, JarvisTurn, LlmRequest, SiteSetting, User


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


def signup(api: TestClient, name: str) -> tuple[dict, int]:
    r = api.post("/api/auth/signup", json={"username": f"{name}{random.randint(0, 10**8)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    api.cookies.clear()  # each test account calls with its own header, not the last signup's cookie
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]


@pytest.fixture(scope="module")
def admin(api) -> Iterator[dict]:
    h, uid = signup(api, "usageboss")
    with Session(engine) as s:
        u = s.get(User, uid)
        u.is_admin = True
        s.add(u)
        s.commit()
    yield h
    with Session(engine) as s:  # never leave a test account as admin
        u = s.get(User, uid)
        u.is_admin = False
        s.add(u)
        s.commit()


@pytest.fixture
def credit_kept() -> Iterator[None]:
    """The credit is a site setting: put back what was there."""
    with Session(engine) as s:
        row = s.get(SiteSetting, ai_usage.CREDIT_KEY)
        before = row.value if row else None
    yield
    with Session(engine) as s:
        row = s.get(SiteSetting, ai_usage.CREDIT_KEY)
        if before is None and row is not None:
            s.delete(row)
        elif before is not None:
            row = row or SiteSetting(key=ai_usage.CREDIT_KEY)
            row.value = before
            s.add(row)
        s.commit()


def by_feature(report: dict) -> dict[str, float]:
    return {f["feature"]: f["today_usd"] for f in report["features"]}


def test_only_admins(api):
    learner, _ = signup(api, "usagelearner")
    assert api.get("/api/admin/ai-usage", headers=learner).status_code == 403
    assert api.put("/api/admin/ai-usage/credit", headers=learner, json={"usd": 5, "since": "2026-12-09"}).status_code == 403


def test_spend_is_split_by_feature_and_only_openai_counts(api, admin):
    before = api.get("/api/admin/ai-usage", headers=admin).json()
    _, uid = signup(api, "usagespender")
    with Session(engine) as s:
        guest = User(username=f"{GUEST_PREFIX}{random.randint(0, 10**8)}", password_hash="x")
        s.add(guest)
        s.commit()
        rows = [("chat", "lab-chat", "openai/gpt-4o-mini", 0.01), ("embeddings", "lab-embed", "openai/text-embedding-3-small", 0.002),
                ("tutor", "lab-chat-smart", "openai/gpt-4o-mini", 0.003), ("chat", "lab-chat", "fake/chat-small", 5.0)]
        for endpoint, alias, model, usd in rows:
            s.add(LlmRequest(user_id=uid, lab_id="usage-lab", endpoint=endpoint, alias=alias, model=model, cost_usd=usd))
        live = JarvisSession(user_id=uid, kind="pro", lab_id="usage-lab")
        old = JarvisSession(user_id=uid, kind="trial", cost_usd=0.02)  # the older engine: no turns, all OpenAI
        visitor = JarvisSession(user_id=guest.id, kind="pro")
        s.add_all([live, old, visitor])
        s.commit()
        guest_id, visitor_id = guest.id, visitor.id
        s.add(JarvisTurn(session_id=live.id, user_id=uid, turn_id="t1", role="jarvis", cost_usd=0.004))
        s.add(JarvisTurn(session_id=visitor_id, user_id=guest_id, turn_id="t2", role="jarvis", cost_usd=0.001))
        s.commit()
    after = api.get("/api/admin/ai-usage", headers=admin).json()
    with Session(engine) as s:  # the visitor account must not linger: Jarvis's tests count visitors per day
        for t in s.exec(select(JarvisTurn).where(JarvisTurn.user_id == guest_id)).all():
            s.delete(t)
        s.commit()
        s.delete(s.get(JarvisSession, visitor_id))
        s.commit()
        s.delete(s.get(User, guest_id))
        s.commit()
    delta = {k: round(v - by_feature(before)[k], 6) for k, v in by_feature(after).items()}
    assert delta["AI labs: chat"] == pytest.approx(0.01, abs=1e-6)  # the fake model's 5 dollars are not OpenAI money
    assert delta["AI labs: embeddings"] == pytest.approx(0.002, abs=1e-6)
    assert delta["Tutor"] == pytest.approx(0.003, abs=1e-6)
    assert delta["Jarvis: learners"] == pytest.approx(0.004, abs=1e-6)
    assert delta["Jarvis: free trial"] == pytest.approx(0.02, abs=1e-6)
    assert delta["Jarvis: home page visitors"] == pytest.approx(0.001, abs=1e-6)
    assert after["totals"]["today_usd"] - before["totals"]["today_usd"] == pytest.approx(0.04, abs=1e-6)
    assert after["users"]["ai_today"] >= before["users"]["ai_today"] + 1
    assert len(after["days"]) == 30
    assert after["projection"]["users"] == 100 and after["projection"]["worst_week_usd"] > 0


def test_credit_left_counts_down_from_a_top_up(api, admin, credit_kept):
    today = api.get("/api/admin/ai-usage", headers=admin).json()["days"][-1]["day"]
    r = api.put("/api/admin/ai-usage/credit", headers=admin, json={"usd": 100, "since": today})
    assert r.status_code == 200, r.text
    c = r.json()["credit"]
    assert c["added_usd"] == 100 and c["since"] == today
    assert c["left_usd"] == pytest.approx(100 - c["spent_since_usd"], abs=0.01)
    assert api.put("/api/admin/ai-usage/credit", headers=admin, json={"usd": 0, "since": today}).status_code == 422
