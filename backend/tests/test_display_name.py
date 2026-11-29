"""The display name (owner, 30 November): /api/me returns it once set, and the profile panel shows it."""
import random
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_me_returns_the_display_name_once_set(api: TestClient) -> None:
    r = api.post("/api/auth/signup", json={"username": f"dn{random.randint(0, 10**8)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert api.get("/api/me", headers=h).json()["display_name"] is None
    assert api.put("/api/me/profile", headers=h, json={"display_name": "Gaurav Sh"}).status_code == 200
    me = api.get("/api/me", headers=h).json()
    assert me["display_name"] == "Gaurav Sh"
    assert me["username"] == r.json()["user"]["username"]  # the username itself does not change
