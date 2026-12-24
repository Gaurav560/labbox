"""The Lite editor and the terminal work on the same files (24 December): a command (git merge, a formatter) can change a
file that is open in the editor. Every listed file carries a version, and a save made from an older one is refused."""
import random

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import workspace_files as wf
from app.db import init_db
from app.labs import init_labs
from app.config import get_settings
from app.main import app

URL = "/api/labs/python-basics/files"


def _client() -> tuple[TestClient, dict]:
    init_labs(get_settings().LABS_DIR)
    init_db()
    c = TestClient(app)
    r = c.post("/api/auth/signup", json={"username": f"files{random.randint(0, 10**9)}", "password": "secret123"})
    return c, {"Authorization": f"Bearer {r.json()['token']}"}


def _listed(c: TestClient, h: dict, path: str) -> str | None:
    found: dict[str, str | None] = {}

    def walk(nodes):
        for n in nodes:
            if n["type"] == "dir":
                walk(n.get("children") or [])
            else:
                found[n["path"]] = n.get("version")
    walk(c.get(URL, headers=h).json())
    return found.get(path)


def test_a_save_from_an_older_text_never_replaces_a_newer_file():
    c, h = _client()
    put = lambda **body: c.put(f"{URL}/content", headers=h, json={"path": "notes.md", **body})
    first = put(content="one\n").json()["version"]
    read = c.get(f"{URL}/content", headers=h, params={"path": "notes.md"}).json()
    assert read["version"] == first == _listed(c, h, "notes.md")

    second = put(content="one\ntwo\n", base=first).json()["version"]  # the editor saves again and again
    assert second != first and _listed(c, h, "notes.md") == second

    # A command in the terminal changes the file; the editor still holds the text of `second`.
    assert put(content="from git merge\n").status_code == 200  # no base: written as before (older pages, scripts)
    r = put(content="one\ntwo\nthree\n", base=second)
    assert r.status_code == 409 and "outside the editor" in r.json()["detail"]
    now = c.get(f"{URL}/content", headers=h, params={"path": "notes.md"}).json()
    assert now["content"] == "from git merge\n"
    assert put(content="one\ntwo\nthree\n", base=now["version"]).status_code == 200


def test_a_file_the_command_deleted_is_not_brought_back_silently():
    c, h = _client()
    v = c.put(f"{URL}/content", headers=h, json={"path": "gone.md", "content": "x"}).json()["version"]
    assert c.delete(URL, headers=h, params={"path": "gone.md"}).status_code == 200
    assert _listed(c, h, "gone.md") is None
    assert c.put(f"{URL}/content", headers=h, json={"path": "gone.md", "content": "xy", "base": v}).status_code == 409
    assert c.put(f"{URL}/content", headers=h, json={"path": "gone.md", "content": "xy"}).status_code == 200


def test_a_file_closed_with_chmod_says_so_and_reset_still_empties_the_folder(tmp_path):
    """Before, the editor showed "Internal Server Error", and Reset lab failed at a folder without its rights (25 December)."""
    (tmp_path / "deep/er").mkdir(parents=True)
    (tmp_path / "deep/er/secret.txt").write_text("x")
    (tmp_path / "plan.txt").write_text("x")
    (tmp_path / "deep/er/secret.txt").chmod(0)
    (tmp_path / "plan.txt").chmod(0o444)
    for work in (lambda: wf.write_file(tmp_path, "plan.txt", "y", 100), lambda: wf.read_file(tmp_path, "deep/er/secret.txt", 100)):
        with pytest.raises(HTTPException) as e:
            work()
        assert e.value.status_code == 403 and "chmod u+rw /workspace/" in e.value.detail
    (tmp_path / "deep/er").chmod(0o555)
    (tmp_path / "deep").chmod(0)
    with pytest.raises(HTTPException) as e:
        wf.delete(tmp_path, "deep")
    assert e.value.status_code == 403
    wf.clear_dir(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_a_file_that_belongs_to_root_says_how_to_take_it_back(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/f").write_text("x")
    (tmp_path / "data/f").chmod(0o444)
    monkeypatch.setattr(wf, "LEARNER_UID", 4242)  # so the folder is somebody else's, as after docker run -v
    with pytest.raises(HTTPException) as e:
        wf.write_file(tmp_path, "data/f", "y", 100)
    assert e.value.status_code == 403 and "docker run --rm -v /workspace:/w busybox chown -R 1000:1000 /w/data" in e.value.detail
