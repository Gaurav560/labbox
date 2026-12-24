"""setup_scope: lab (29 November): chapters that share one system (Postgres on call rebuilds Gridpay's database for
each chapter's incident). Coming back to a chapter whose setup is not the one in place runs it again; labs with the
default scope still run each chapter's setup once. setup_every_start (24 December): a setup that keeps programs running
runs again after the machine was stopped."""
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


def test_a_setup_whose_programs_ended_with_the_machine_runs_again(client: TestClient, monkeypatch):
    lab = labs.get_lab(LAB)
    chapter, other = [c for c in lab.chapters if c.setup][:2]
    monkeypatch.setattr(chapter, "setup_every_start", True)
    start = {"at": "2026-12-24T10:00:00Z"}
    monkeypatch.setattr(lab_setup, "machine_start", lambda lab, ws, ch: start["at"])
    h = _signup(client)
    assert _open(client, h, chapter.id) is True
    assert _open(client, h, chapter.id) is False  # the machine is still running: nothing to do
    assert _open(client, h, other.id) is True
    start["at"] = "2026-12-25T08:00:00Z"  # stopped in the evening, started again the next morning
    assert _open(client, h, other.id) is False  # an ordinary setup stays done
    assert _open(client, h, chapter.id) is True
    assert _open(client, h, chapter.id) is False
    assert client.ran == [chapter.id, other.id, chapter.id]


def test_every_start_needs_a_setup():
    lab = labs.get_lab(LAB).model_dump()
    bare = next(c for c in lab["chapters"] if not c["setup"])
    with pytest.raises(ValueError, match="setup_every_start needs a setup"):
        labs.LabConfig.model_validate(lab | {"chapters": [bare | {"setup_every_start": True}]})


@pytest.mark.parametrize("after, ended, status", [
    ("gone", 137, 409), ("stopped", 137, 409), ("another machine", 137, 409), ("still running", 1, 500),
    ("another machine", 0, 409), ("still running", 0, None)])  # a setup that just ended when the reset came does not count for the new machine
def test_stop_or_reset_during_a_setup_is_not_a_fault_of_the_chapter(monkeypatch, tmp_path, after, ended, status):
    from types import SimpleNamespace

    from docker.errors import NotFound
    from fastapi import HTTPException

    lab = labs.init_labs(get_settings().LABS_DIR) or labs.get_lab(LAB)
    chapter = next(c for c in lab.chapters if c.setup)
    first = SimpleNamespace(id="a", status="running", exec_run=lambda *a, **k: SimpleNamespace(exit_code=ended, output=b""))
    seen = [first]

    def get(name):
        if seen:
            return seen.pop()
        if after == "gone":
            raise NotFound("no such container")
        return SimpleNamespace(id="b" if after == "another machine" else "a", status="exited" if after == "stopped" else "running")

    monkeypatch.setattr(containers, "client", lambda: SimpleNamespace(containers=SimpleNamespace(get=get)))
    ws = Workspace(user_id=0, lab_id=LAB, container_name="fake", volume_path=str(tmp_path / "ws"))
    try:
        lab_setup.exec_setup(lab, ws, chapter)
        got = None
    except HTTPException as e:
        got = e.status_code
    assert got == status
