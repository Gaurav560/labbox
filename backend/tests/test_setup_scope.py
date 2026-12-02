"""setup_scope: lab (29 November): chapters that share one system (Postgres on call rebuilds Gridpay's database for
each chapter's incident). Coming back to a chapter whose setup is not the one in place runs it again; labs with the
default scope still run each chapter's setup once."""
import random

import pytest
from fastapi.testclient import TestClient

from app import containers, lab_setup, labs
from app.config import get_settings
from app.db import init_db
from app.main import app
from app.models import Workspace

LAB = "linux-on-call"  # any lab whose chapters have setups; the scope is switched in the test


@pytest.fixture()
def client(tmp_path, monkeypatch):
    labs.init_labs(get_settings().LABS_DIR)
    init_db()
    ran: list[str] = []
    ws = Workspace(user_id=0, lab_id=LAB, container_name="fake", volume_path=str(tmp_path / "ws"))
    monkeypatch.setattr(containers, "ensure_workspace", lambda session, user, lab, chapter_id=None: ws)
    monkeypatch.setattr(lab_setup, "exec_setup", lambda lab, w, chapter: ran.append(chapter.id))
    c = TestClient(app)
    c.ran = ran
    return c


def _signup(client: TestClient) -> dict:
    r = client.post("/api/auth/signup", json={"username": f"scope{random.randint(0, 10**9)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _open(client, h, chapter):
    r = client.post(f"/api/labs/{LAB}/chapters/{chapter}/setup", headers=h)
    assert r.status_code == 200, r.text
    return r.json()["ran"]


def test_a_shared_system_is_set_up_again_for_the_chapter_you_come_back_to(client: TestClient, monkeypatch):
    lab = labs.get_lab(LAB)
    monkeypatch.setattr(lab, "setup_scope", "lab")
    first, second = [c.id for c in lab.chapters if c.setup][:2]
    h = _signup(client)
    assert _open(client, h, first) is True
    assert _open(client, h, first) is False  # still in place: nothing runs
    assert _open(client, h, second) is True
    assert _open(client, h, first) is True  # back to the first chapter: its setup runs again
    assert client.ran == [first, second, first]


def test_the_default_scope_runs_each_setup_once(client: TestClient):
    lab = labs.get_lab(LAB)
    assert lab.setup_scope == "chapter"
    first, second = [c.id for c in lab.chapters if c.setup][:2]
    h = _signup(client)
    assert [_open(client, h, c) for c in (first, second, first)] == [True, True, False]
    assert client.ran == [first, second]
