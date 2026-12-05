"""The login as an HttpOnly cookie with a CSRF check, and the terminal's one-minute ticket (owner, 5 December)."""
import random
import time

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import auth, terminal
from app.config import get_settings
from app.db import engine, init_db
from app.labs import init_labs
from app.main import app
from app.models import User

LAB = "python-basics"


@pytest.fixture()
def client() -> TestClient:
    init_labs(get_settings().LABS_DIR)
    init_db()
    return TestClient(app)


def signup(client: TestClient, **kw) -> dict:
    r = client.post("/api/auth/signup", json={"username": f"ck{random.randint(0, 10**9)}", "password": "secret123"}, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def set_cookies(r) -> list[str]:
    return r.headers.get_list("set-cookie")


def test_sign_in_sets_an_httponly_login_cookie_and_a_readable_csrf_cookie(client):
    r = client.post("/api/auth/signup", json={"username": f"ck{random.randint(0, 10**9)}", "password": "secret123"})
    cookies = set_cookies(r)
    login = next(c for c in cookies if c.startswith("labbox_session="))
    csrf = next(c for c in cookies if c.startswith("labbox_csrf="))
    assert "HttpOnly" in login and "SameSite=lax" in login and "Path=/" in login
    assert "HttpOnly" not in csrf
    for c in (login, csrf):
        assert "Domain=" not in c  # host-only: never sent to another address such as the IDE's
    assert client.cookies.get("labbox_csrf") == auth.csrf_for(r.json()["token"])


def test_on_https_the_cookies_are_secure_and_carry_the_host_prefix(client):
    r = client.post("/api/auth/signup", json={"username": f"ck{random.randint(0, 10**9)}", "password": "secret123"},
                    headers={"X-Forwarded-Proto": "https"})
    names = [c.split("=", 1)[0] for c in set_cookies(r)]
    assert names == ["__Host-labbox_session", "__Host-labbox_csrf"]
    assert all("Secure" in c for c in set_cookies(r))


def test_the_cookie_alone_signs_reads_in(client):
    me = signup(client)["user"]
    assert client.get("/api/me").json()["id"] == me["id"]


def test_a_change_by_cookie_needs_the_csrf_header(client):
    signup(client)
    body = {"mode": "off"}
    r = client.put("/api/jarvis/settings", json=body)
    assert r.status_code == 403 and "CSRF" in r.json()["detail"]
    r = client.put("/api/jarvis/settings", json=body, headers={"X-CSRF-Token": "0" * 40})
    assert r.status_code == 403
    r = client.put("/api/jarvis/settings", json=body, headers={"X-CSRF-Token": client.cookies.get("labbox_csrf")})
    assert r.status_code == 200, r.text


def test_a_change_by_cookie_from_another_site_is_refused(client):
    signup(client)
    good = {"X-CSRF-Token": client.cookies.get("labbox_csrf")}
    r = client.put("/api/jarvis/settings", json={"mode": "off"}, headers={**good, "Origin": "https://evil.example"})
    assert r.status_code == 403 and "LabBox page" in r.json()["detail"]
    # The IDE's own address is another origin too: its pages may not change anything on the main site.
    r = client.put("/api/jarvis/settings", json={"mode": "off"}, headers={**good, "Origin": "http://ide.testserver"})
    assert r.status_code == 403
    r = client.put("/api/jarvis/settings", json={"mode": "off"}, headers={**good, "Origin": "http://testserver"})
    assert r.status_code == 200


def test_the_authorization_header_still_works_without_csrf(client):
    token = signup(client)["token"]
    client.cookies.clear()
    r = client.put("/api/jarvis/settings", json={"mode": "off"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200


def test_a_planted_csrf_cookie_does_not_help(client):
    """Another address (a subdomain) could plant its own CSRF cookie; the value is signed for one login, so a planted
    one never matches."""
    signup(client)
    client.cookies.set("labbox_csrf", "planted")
    r = client.put("/api/jarvis/settings", json={"mode": "off"}, headers={"X-CSRF-Token": "planted"})
    assert r.status_code == 403


def test_an_old_stored_login_moves_into_the_cookie(client):
    token = signup(client)["token"]
    client.cookies.clear()
    assert client.post("/api/auth/session").status_code == 401
    r = client.post("/api/auth/session", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and client.cookies.get("labbox_session") == token
    assert client.get("/api/me").status_code == 200


def test_logout_removes_both_cookies(client):
    signup(client)
    r = client.post("/api/auth/logout")
    assert r.status_code == 200
    assert all("Max-Age=0" in c or "expires=" in c.lower() for c in set_cookies(r))
    assert client.get("/api/me").status_code == 401


def test_another_site_cannot_sign_a_browser_in_or_out(client):
    r = client.post("/api/auth/signup", json={"username": f"ck{random.randint(0, 10**9)}", "password": "secret123"},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and not set_cookies(r)
    assert client.post("/api/auth/logout", headers={"Origin": "https://evil.example"}).status_code == 403


# ---------------------------------------------------------------- the terminal ticket


def ticket(client: TestClient, token: str, lab: str = LAB) -> str:
    r = client.post(f"/api/labs/{lab}/terminal/ticket", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    assert r.json()["expires_in"] == 60
    return r.json()["ticket"]


def test_a_ticket_is_for_one_lab_and_one_minute(client):
    token = signup(client)["token"]
    uid = auth.jwt.decode(token, get_settings().JWT_SECRET, algorithms=[auth.ALGORITHM])["sub"]
    t = ticket(client, token)
    with Session(engine) as s:
        assert terminal.redeem_ticket(t, "java-basics", s) is None  # another lab
        assert str(terminal.redeem_ticket(t, LAB, s).id) == uid
        assert terminal.redeem_ticket(t, LAB, s) is None  # it works once
        user = s.get(User, int(uid))
        old = auth.jwt.encode({"sub": uid, "scope": terminal.TICKET_SCOPE, "lab": LAB, "exp": int(time.time()) - 1,
                               "jti": "x1"}, get_settings().JWT_SECRET, algorithm=auth.ALGORITHM)
        assert terminal.redeem_ticket(old, LAB, s) is None  # expired
        assert terminal.redeem_ticket(token, LAB, s) is None  # a login is not a ticket
        assert user is not None


def test_a_ticket_is_never_a_login(client):
    token = signup(client)["token"]
    t = ticket(client, token)
    client.cookies.clear()
    assert client.get("/api/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401


def test_the_terminal_refuses_a_used_ticket_and_another_site(client):
    token = signup(client)["token"]
    t = ticket(client, token)
    with Session(engine) as s:
        assert terminal.redeem_ticket(t, LAB, s) is not None
    with client.websocket_connect(f"/ws/terminal/{LAB}?ticket={t}") as ws:
        msg = ws.receive_json()
    assert msg == {"type": "error", "message": "Not authenticated"}
    t2 = ticket(client, token)
    with client.websocket_connect(f"/ws/terminal/{LAB}?ticket={t2}", headers={"Origin": "https://evil.example"}) as ws:
        msg = ws.receive_json()
    assert msg["type"] == "error" and "LabBox page" in msg["message"]


def test_the_terminal_accepts_its_own_page_on_any_address(client):
    """5 December: a WebSocket's scheme is ws, its page's Origin http: the Ukiyo dev server (5174, not in CORS_ORIGINS)
    was refused as "another site"."""
    token = signup(client)["token"]
    t = ticket(client, token)
    with Session(engine) as s:
        assert terminal.redeem_ticket(t, LAB, s) is not None  # used up: no machine starts, but the address is checked first
    with client.websocket_connect(f"/ws/terminal/{LAB}?ticket={t}", headers={"Origin": "http://testserver"}) as ws:
        msg = ws.receive_json()
    assert msg == {"type": "error", "message": "Not authenticated"}  # past the address check


def test_on_https_a_plain_named_login_cookie_is_ignored(client):
    """Security review, 5 December: on HTTPS only __Host-labbox_session counts. A plain labbox_session could have been
    planted by another address under labs.telusko.com (the IDE address runs learners' code)."""
    token = signup(client)["token"]
    client.cookies.clear()
    https = {"X-Forwarded-Proto": "https"}
    client.cookies.set("labbox_session", token)
    assert client.get("/api/me", headers=https).status_code == 401
    assert client.get("/api/me").status_code == 200  # plain HTTP (development) uses the plain name
    client.cookies.clear()
    client.cookies.set("__Host-labbox_session", token)
    assert client.get("/api/me", headers=https).status_code == 200
    # Signing out on HTTPS clears the plain names too.
    r = client.post("/api/auth/logout", headers=https)
    names = sorted(c.split("=", 1)[0] for c in r.headers.get_list("set-cookie"))
    assert names == ["__Host-labbox_csrf", "__Host-labbox_session", "labbox_csrf", "labbox_session"]
