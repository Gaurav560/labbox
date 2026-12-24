"""How a test swaps a dependency, on a small app of its own. Run it: python -m pytest -q try_override.py"""
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

app = FastAPI()


class NoteIn(BaseModel):
    text: str


def require_desk(x_desk_key: Annotated[str | None, Header()] = None) -> str:
    """The guard of chapter 11: without the key, nobody gets in."""
    if x_desk_key != "riverside-desk-7":
        raise HTTPException(status_code=401, detail="Only staff at a desk can do this")
    return "Riverside"


@app.post("/notes", status_code=201)
def add_note(note: NoteIn, desk: Annotated[str, Depends(require_desk)]):
    return {"text": note.text, "desk": desk}


def no_guard() -> str:
    """Stands in for require_desk in the tests: no key needed, and the desk is always Airport."""
    return "Airport"


@pytest.fixture
def client():
    app.dependency_overrides[require_desk] = no_guard  # where a route asks for require_desk, call no_guard
    yield TestClient(app)                              # the test runs here
    app.dependency_overrides.clear()                   # the test is over: the real guard is back


def test_a_note_knows_its_desk(client):
    response = client.post("/notes", json={"text": "the lamp is broken"})
    assert response.status_code == 201
    assert response.json() == {"text": "the lamp is broken", "desk": "Airport"}


def test_without_a_key_nobody_gets_in():
    response = TestClient(app).post("/notes", json={"text": "the lamp is broken"})
    assert response.status_code == 401
