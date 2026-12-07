"""VS Code and Preview on their own address (IDE_ORIGIN; owner, 5 December). The machine itself is not needed here: the
address split, the sign-in hand-off and the bridge file are all decided before the proxy is reached."""
import random

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import ide, ide_origin, preview
from app.config import get_settings
from app.db import init_db
from app.labs import init_labs
from app.main import app

LAB = "fastapi-first-api"  # a lab with a preview port
IDE = "ide.testserver"
FRAME = {"host": IDE, "sec-fetch-dest": "iframe", "sec-fetch-site": "same-site"}  # the lab page's own frame
APP = "http://testserver"


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    return TestClient(app)


@pytest.fixture()
def split(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "IDE_ORIGIN", f"http://{IDE}")
    monkeypatch.setattr(s, "PUBLIC_URL", APP)
    return s


def signup(client: TestClient) -> dict:
    r = client.post("/api/auth/signup", json={"username": f"io{random.randint(0, 10**9)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    client.cookies.clear()  # the tests below sign in by header; cookies of each address are set where they belong
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_without_an_ide_address_nothing_changes(client):
    h = signup(client)
    r = client.post(f"/api/labs/{LAB}/preview/ticket", headers=h)
    assert r.status_code == 200 and r.json()["origin"] == "" and r.json()["login"] == ""
    assert any(c.startswith(f"{preview.COOKIE}=") and "Path=/preview" in c for c in r.headers.get_list("set-cookie"))
    assert client.get("/ide-login", params={"ticket": "x", "next": f"/preview/{LAB}/8000/"}).status_code == 404
    js = client.get("/api/ide/bridge.js")
    assert js.status_code == 200 and "javascript" in js.headers["content-type"] and 'lb: "vscode"' in js.text


def test_vs_codes_page_loads_the_bridge_and_names_the_sites_it_may_talk_to(split):
    page = ide.inject_defaults("<html><head></head><body></body></html>")
    assert '<script src="/api/ide/bridge.js" data-parents="[&quot;http://testserver&quot;' in page


def test_the_main_address_no_longer_serves_vs_code_or_preview(client, split):
    signup(client)
    for path in (f"/preview/{LAB}/8000/", f"/ide/{LAB}/", "/ide-login"):
        r = client.get(path)
        assert r.status_code == 404 and "from the lab page" in r.text, path


def test_the_ide_address_serves_nothing_else(client, split):
    h = signup(client)
    for path in ("/", "/api/me", "/api/labs", "/c/ABCDEFGH", "/metrics"):
        r = client.get(path, headers={**h, "host": IDE})
        assert r.status_code == 404, path
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect("/ws/terminal/python-basics?token=x", headers={"host": IDE}):
            pass
    assert closed.value.code == 4404
    js = client.get("/api/ide/bridge.js", headers={"host": IDE})
    assert js.status_code == 200
    # Only the main site may show the IDE address in a frame.
    assert js.headers["content-security-policy"].startswith("frame-ancestors 'self' http://testserver")  # and VS Code's own frames


def test_the_lab_page_gets_a_one_minute_sign_in_link_for_the_ide_address(client, split):
    h = signup(client)
    r = client.post(f"/api/labs/{LAB}/preview/ticket", headers=h)
    assert r.status_code == 200, r.text
    info = r.json()
    assert info["origin"] == f"http://{IDE}" and info["login"].startswith(f"http://{IDE}/ide-login?ticket=")
    assert not r.headers.get_list("set-cookie")  # the main address sets no preview pass any more
    ticket = info["login"].split("ticket=", 1)[1]
    nxt = f"/preview/{LAB}/8000/items?x=1"

    r = client.get("/ide-login", params={"ticket": ticket, "next": nxt}, headers=FRAME, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == nxt
    assert r.headers["cache-control"] == "no-store" and r.headers["referrer-policy"] == "no-referrer"
    cookie = next(c for c in r.headers.get_list("set-cookie") if c.startswith(f"{preview.COOKIE}="))
    assert "HttpOnly" in cookie and "Path=/" in cookie and "SameSite=strict" in cookie and "Domain=" not in cookie
    pass_ = cookie.split(";", 1)[0].split("=", 1)[1]
    assert preview._user(pass_) is not None  # a preview pass, and never a login:
    assert client.get("/api/me", headers={"Authorization": f"Bearer {pass_}"}).status_code == 401

    # Used once. A frame that reloads still gets through with the pass it already has; without it, a kind refusal.
    client.cookies.clear()
    again = dict(params={"ticket": ticket, "next": nxt}, follow_redirects=False)
    assert client.get("/ide-login", headers={**FRAME, "cookie": f"{preview.COOKIE}={pass_}"}, **again).status_code == 303
    r = client.get("/ide-login", headers=FRAME, **again)
    assert r.status_code == 403 and "expired" in r.text


@pytest.mark.parametrize("nxt", ["https://evil.example/", "//evil.example/x", "/api/me", "/ide-login", "/preview",
                                 "/ide/lab//x", "/ide/lab/\\evil", ""])
def test_the_sign_in_link_only_goes_on_to_vs_code_or_preview(client, split, nxt):
    h = signup(client)
    ticket = client.post(f"/api/labs/{LAB}/preview/ticket", headers=h).json()["login"].split("ticket=", 1)[1]
    r = client.get("/ide-login", params={"ticket": ticket, "next": nxt}, headers=FRAME, follow_redirects=False)
    assert r.status_code == 404


def test_vs_code_answers_with_its_address_and_a_sign_in_link(client, split, monkeypatch):
    h = signup(client)
    monkeypatch.setattr(ide, "for_lab", lambda lab: True)
    monkeypatch.setattr("app.containers.upgrade_for_ide", lambda *a: None)
    monkeypatch.setattr("app.containers.ensure_workspace", lambda *a: None)
    monkeypatch.setattr(ide, "start", lambda *a: None)
    monkeypatch.setattr(ide, "wait_ready", lambda *a: True)
    r = client.post(f"/api/labs/{LAB}/ide", headers=h)
    assert r.status_code == 200, r.text
    info = r.json()
    assert info["url"].startswith(f"http://{IDE}/ide/{LAB}/?tkn=") and info["login"].startswith(f"http://{IDE}/ide-login?ticket=")
    assert not r.headers.get_list("set-cookie")
    assert ide_origin.safe_next(info["url"].removeprefix(f"http://{IDE}")) is not None


@pytest.mark.parametrize("headers", [
    {"sec-fetch-dest": "document", "sec-fetch-site": "cross-site"},  # another site sends the browser to the link
    {"sec-fetch-dest": "iframe", "sec-fetch-site": "cross-site"},  # another site frames it
    {"sec-fetch-dest": "document", "sec-fetch-site": "same-site"},  # opened as a page, not by the lab page's frame
    {"referer": "https://evil.example/page"},  # an old browser, from another site
    {},  # nothing says where it came from
])
def test_the_sign_in_link_works_only_inside_the_lab_page(client, split, headers):
    """Security review, 5 December: otherwise another site could sign the learner's IDE address in as the ATTACKER (their
    own fresh ticket), and the learner's Preview would show the attacker's app next to the learner's VS Code."""
    h = signup(client)
    ticket = client.post(f"/api/labs/{LAB}/preview/ticket", headers=h).json()["login"].split("ticket=", 1)[1]
    r = client.get("/ide-login", params={"ticket": ticket, "next": f"/preview/{LAB}/8000/"},
                   headers={"host": IDE, **headers}, follow_redirects=False)
    assert r.status_code == 403 and "inside the lab page" in r.text
    assert not r.headers.get_list("set-cookie")
    # The ticket was not used up: the lab page's own frame still signs in with it.
    ok = client.get("/ide-login", params={"ticket": ticket, "next": f"/preview/{LAB}/8000/"}, headers=FRAME,
                    follow_redirects=False)
    assert ok.status_code == 303


def test_an_old_browser_signs_in_from_the_main_sites_page(client, split):
    h = signup(client)
    ticket = client.post(f"/api/labs/{LAB}/preview/ticket", headers=h).json()["login"].split("ticket=", 1)[1]
    r = client.get("/ide-login", params={"ticket": ticket, "next": f"/preview/{LAB}/8000/"},
                   headers={"host": IDE, "referer": f"{APP}/labs/{LAB}"}, follow_redirects=False)
    assert r.status_code == 303
