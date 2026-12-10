"""GET /api/proxy/auth: Caddy asks it before every VS Code or Preview websocket (DECISIONS.md, 10 December), then
connects the browser to the machine it names. The real Caddy rule is tested in test_caddy_machine_ws.py; here, the
backend's answer. No machine is needed: the address lookup is replaced where a running machine would be."""
import random

import pytest
from fastapi.testclient import TestClient

from app import containers, ide, preview, services
from app.config import get_settings
from app.db import init_db
from app.labs import get_lab, init_labs
from app.main import app

LAB = "fastapi-first-api"  # a lab with a preview port
MACHINE = "10.250.0.9"


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    return TestClient(app)


@pytest.fixture()
def running(monkeypatch):
    """Every learner's machine is 'running' at MACHINE; the name asked for is recorded."""
    asked: list[str] = []

    def ip(name, prefer_network=None):
        asked.append(name)
        return MACHINE

    monkeypatch.setattr(services, "container_ip", ip)
    return asked


def learner(client: TestClient) -> tuple[dict, str]:
    r = client.post("/api/auth/signup", json={"username": f"pa{random.randint(0, 10**9)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    client.cookies.clear()
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    r = client.post(f"/api/labs/{LAB}/preview/ticket", headers=h)
    assert r.status_code == 200, r.text
    pass_ = next(c.split(";")[0].split("=", 1)[1] for c in r.headers.get_list("set-cookie") if c.startswith(preview.COOKIE + "="))
    client.cookies.clear()
    return h, pass_


def ask(client: TestClient, uri: str, cookie: str = "", host: str = "testserver"):
    return client.get("/api/proxy/auth", headers={"x-forwarded-uri": uri, "x-forwarded-host": host, "cookie": cookie})


def test_a_preview_websocket_goes_to_the_learners_own_machine(client, running):
    _, p = learner(client)
    port = get_lab(LAB).preview[0].port
    r = ask(client, f"/preview/{LAB}/{port}/socket.io/?EIO=4&t=x", f"{preview.COOKIE}={p}; theme=dark; __Host-labbox_session=s")
    assert r.status_code == 200, r.text
    assert r.headers[preview.UPSTREAM_HEADER] == f"{MACHINE}:{port}"
    assert r.headers[preview.PATH_HEADER] == "/socket.io/?EIO=4&t=x"
    assert r.headers[preview.COOKIE_HEADER] == "theme=dark"  # never the pass or the login
    assert r.headers["cache-control"] == "no-store"
    assert running and running[0].startswith("lab-")


def test_no_pass_a_closed_port_or_a_stopped_machine_get_no_address(client, running, monkeypatch):
    _, p = learner(client)
    port = get_lab(LAB).preview[0].port
    r = ask(client, f"/preview/{LAB}/{port}/ws")
    assert r.status_code == 403 and preview.UPSTREAM_HEADER not in r.headers
    r = ask(client, f"/preview/{LAB}/{port}/ws", f"{preview.COOKIE}=forged")
    assert r.status_code == 403
    r = ask(client, f"/preview/{LAB}/22/ws", f"{preview.COOKIE}={p}")  # a port the lab does not open
    assert r.status_code == 403 and "not open for preview" in r.text
    monkeypatch.setattr(services, "container_ip", lambda name, prefer_network=None: None)
    r = ask(client, f"/preview/{LAB}/{port}/ws", f"{preview.COOKIE}={p}")
    assert r.status_code == 503 and "not running" in r.text
    assert preview.UPSTREAM_HEADER not in r.headers


def test_the_address_is_always_the_pass_holders_own(client, running):
    """Two learners: each pass leads only to its own machine, whatever the address asks for (it names no user)."""
    _, a = learner(client)
    _, b = learner(client)
    port = get_lab(LAB).preview[0].port
    for p in (a, b):
        assert ask(client, f"/preview/{LAB}/{port}/", f"{preview.COOKIE}={p}").status_code == 200
    assert len(set(running)) == 2  # two different machine names


def test_vs_code_keeps_its_whole_path(client, running, monkeypatch):
    _, p = learner(client)
    monkeypatch.setattr(ide, "available", lambda: True)
    monkeypatch.setattr(ide, "for_lab", lambda lab: True)
    r = ask(client, f"/ide/{LAB}/?reconnectionToken=r1&skipWebSocketFrames=false", f"vscode-tkn=t; {preview.COOKIE}={p}")
    assert r.status_code == 200, r.text
    assert r.headers[preview.UPSTREAM_HEADER] == f"{MACHINE}:{ide.PORT}"
    assert r.headers[preview.PATH_HEADER] == f"/ide/{LAB}/?reconnectionToken=r1&skipWebSocketFrames=false"
    assert r.headers[preview.COOKIE_HEADER] == "vscode-tkn=t"
    monkeypatch.setattr(ide, "for_lab", lambda lab: False)
    assert ask(client, f"/ide/{LAB}/", f"{preview.COOKIE}={p}").status_code == 404


@pytest.mark.parametrize("uri", ["", "/api/me", "/preview/x", f"/preview/{LAB}/abc/", "/ide/../etc", f"/preview/{LAB}/8000/a b",
                                 f"/preview/{LAB}/8000/\r\nX: y", "//evil.example/ide/x"])
def test_anything_else_gets_no_address(client, running, uri):
    _, p = learner(client)
    r = ask(client, uri, f"{preview.COOKIE}={p}")
    assert r.status_code in (400, 404), (uri, r.status_code)
    assert preview.UPSTREAM_HEADER not in r.headers


def test_with_an_ide_address_only_that_address_gets_one(client, running, monkeypatch):
    _, p = learner(client)  # the pass first (with an IDE address the main site hands out a sign-in link instead)
    s = get_settings()
    monkeypatch.setattr(s, "IDE_ORIGIN", "http://ide.testserver")
    monkeypatch.setattr(s, "PUBLIC_URL", "http://testserver")
    port = get_lab(LAB).preview[0].port
    r = ask(client, f"/preview/{LAB}/{port}/ws", f"{preview.COOKIE}={p}")  # asked on the main address
    assert r.status_code == 404
    r = client.get("/api/proxy/auth", headers={"host": "ide.testserver", "x-forwarded-host": "ide.testserver",
                                               "x-forwarded-uri": f"/preview/{LAB}/{port}/ws", "cookie": f"{preview.COOKIE}={p}"})
    assert r.status_code == 200 and r.headers[preview.UPSTREAM_HEADER] == f"{MACHINE}:{port}"


def test_typing_in_vs_code_keeps_the_machine_awake(client, running):
    h, _ = learner(client)
    from sqlmodel import Session, select

    from app.db import engine
    from app.models import Workspace
    assert client.post(f"/api/labs/{LAB}/active", headers=h).status_code == 204  # no workspace yet: nothing made
    with Session(engine) as s:
        uid = client.get("/api/me", headers=h).json()["id"]
        assert s.exec(select(Workspace).where(Workspace.user_id == uid, Workspace.lab_id == LAB)).first() is None
    client.get(f"/api/labs/{LAB}/files", headers=h)  # makes the workspace
    with Session(engine) as s:
        ws = s.exec(select(Workspace).where(Workspace.user_id == uid, Workspace.lab_id == LAB)).one()
        old = ws.last_active_at.replace(year=ws.last_active_at.year - 1)
        ws.last_active_at = old
        s.add(ws)
        s.commit()
    assert client.post(f"/api/labs/{LAB}/active", headers=h).status_code == 204
    with Session(engine) as s:
        ws = s.exec(select(Workspace).where(Workspace.user_id == uid, Workspace.lab_id == LAB)).one()
        assert ws.last_active_at > old
    assert client.post("/api/labs/no-such-lab/active", headers=h).status_code == 404
