"""Custom labs (owner, 9 December; app/custom_labs.py): Pro only, 2 a month, follow-up questions, a build checked like
test-lab, private to its owner, spend recorded. The model is the fake provider (conftest): a canned spec."""
import random
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import ai_usage, checker, custom_labs
from app.config import get_settings
from app.db import engine
from app.labs import load_lab
from app.models import User

ANSWERS = {"topic": "Summing stock counts in a shop", "goal": "work", "level": "some", "language": "python",
           "project": "my uncle's hardware shop", "known": "loops and lists", "chapters": 3, "avoid": ""}


@pytest.fixture(scope="module")
def api() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as c:
        yield c


def signup(api: TestClient, pro: bool = True) -> tuple[dict, int]:
    r = api.post("/api/auth/signup", json={"username": f"maker{random.randint(0, 10**8)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    api.cookies.clear()
    uid = r.json()["user"]["id"]
    with Session(engine) as s:
        u = s.get(User, uid)
        u.plan, u.pro_until = ("pro" if pro else "free"), None
        s.add(u)
        s.commit()
    return {"Authorization": f"Bearer {r.json()['token']}"}, uid


def test_custom_labs_are_for_pro(api):
    h, _ = signup(api, pro=False)
    r = api.post("/api/custom-labs", headers=h, json=ANSWERS)
    assert r.status_code == 402
    assert api.get("/api/custom-labs", headers=h).json()["pro"] is False


def test_answers_are_checked(api):
    h, _ = signup(api)
    assert api.post("/api/custom-labs", headers=h, json={**ANSWERS, "language": "cobol"}).status_code == 400
    assert api.post("/api/custom-labs", headers=h, json={**ANSWERS, "topic": "x"}).status_code == 422
    assert api.post("/api/custom-labs", headers=h, json={**ANSWERS, "chapters": 9}).status_code == 422


def test_the_interview_asks_three_follow_ups(api):
    h, _ = signup(api)
    r = api.post("/api/custom-labs", headers=h, json=ANSWERS)
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["status"] == "interview" and len(got["followups"]) == 3 and got["lab_id"].startswith("custom-u")


def test_the_daily_budget_stops_new_builds(api, monkeypatch):
    h, _ = signup(api)
    monkeypatch.setattr(get_settings(), "CUSTOM_LAB_DAILY_USD", 0.0)
    assert api.post("/api/custom-labs", headers=h, json=ANSWERS).status_code == 503


def test_a_spec_renders_into_a_lab_that_loads(tmp_path):
    dest = tmp_path / "custom-u1-1"
    custom_labs.render(custom_labs.fake_spec(""), "custom-u1-1", "python", 1, dest)
    lab = load_lab(dest)
    assert lab.owner_user_id == 1 and not lab.listed and len(lab.chapters) == 3
    assert (dest / "tests" / lab.chapters[0].id / "check_total_1.py").is_file()
    assert "TODO (task total_1)" in (dest / "starter" / lab.chapters[0].id / "total1.py").read_text()
    assert ":::step{type=try" in (dest / "chapters" / f"{lab.chapters[0].id}.md").read_text()


def test_spend_shows_as_custom_labs(api):
    h, uid = signup(api)
    api.post("/api/custom-labs", headers=h, json=ANSWERS)
    with Session(engine) as s:
        report = ai_usage.report(s)
    assert any(f.feature == "Custom labs" and f.calls_30d >= 1 for f in report.features)


@pytest.mark.docker
def test_a_build_is_checked_private_and_counted(api):
    h, uid = signup(api)
    first = api.post("/api/custom-labs", headers=h, json=ANSWERS).json()
    built = api.post(f"/api/custom-labs/{first['id']}/build", headers=h, json={"answers": ["the totals", "at the shop", "basics"]})
    assert built.status_code == 200, built.text
    state = api.get(f"/api/custom-labs/{first['id']}", headers=h).json()
    assert state["status"] == "ready", state
    lab_id = state["lab_id"]
    detail = api.get(f"/api/labs/{lab_id}", headers=h)
    assert detail.status_code == 200 and len(detail.json()["chapters"]) == 3
    other, _ = signup(api)
    assert api.get(f"/api/labs/{lab_id}", headers=other).status_code == 404
    assert api.get(f"/api/labs/{lab_id}/chapters/{detail.json()['chapters'][1]['id']}", headers=other).status_code == 404
    # The monthly allowance: two builds, then no more.
    second = api.post("/api/custom-labs", headers=h, json=ANSWERS).json()
    api.post(f"/api/custom-labs/{second['id']}/build", headers=h, json={"answers": []})
    assert api.post("/api/custom-labs", headers=h, json=ANSWERS).status_code == 429
    mine = api.get("/api/custom-labs", headers=h).json()
    assert mine["used"] == 2 and mine["monthly"] == 2


@pytest.mark.docker
def test_a_javascript_lab_passes_its_own_test_lab(tmp_path):
    spec = custom_labs.fake_spec("")
    for n, ch in enumerate(spec["chapters"], 1):
        t = ch["tasks"][0]
        t["file"] = f"total{n}.js"
        t["starter"] = f"export function total(nums) {{\n  // TODO (task total_{n}): the sum\n  return -1;\n}}\n"
        t["solution"] = "export function total(nums) {\n  return nums.reduce((a, b) => a + b, 0);\n}\n"
    dest = tmp_path / "custom-u2-1"
    custom_labs.render(spec, "custom-u2-1", "javascript", 2, dest)
    assert custom_labs.test_lab(dest) == []


@pytest.mark.docker
@pytest.mark.parametrize("language", ["python", "javascript"])
def test_a_right_answer_in_another_shape_is_accepted(tmp_path, language):
    """Properties in another order and the last digit of a decimal number never make a right answer wrong; a wrong value does."""
    js = language == "javascript"
    ext, folder = (".js", "javascript") if js else (".py", "python")

    def code(body: str) -> str:
        return f"export function bill(a, b) {{\n  {body}\n}}\n" if js else f"def bill(a, b):\n    {body}\n"

    right = "return { total: a + b, items: [a, b] };" if js else "return {'total': a + b, 'items': [a, b]}"
    other = "return { items: [a, b], total: Math.fround(0) + b + a };" if js else "return {'items': [a, b], 'total': round(b + a, 12)}"
    wrong = "return { total: a + b, items: [b, a] };" if js else "return {'total': a + b, 'items': [b, a]}"
    spec = custom_labs.fake_spec("")
    spec["chapters"] = spec["chapters"][:1]
    want = "{total: 0.3, items: [0.1, 0.2]}" if js else "{'total': 0.3, 'items': [0.1, 0.2]}"
    spec["chapters"][0]["tasks"] = [{**spec["chapters"][0]["tasks"][0], "id": "bill", "file": f"bill{ext}", "func": "bill", "starter": code("return 0;" if js else "return 0  # TODO (task bill)"),
                                     "solution": code(right), "cases": [["0.1, 0.2", want], ["1, 2", want.replace("0.3", "3").replace("0.1", "1").replace("0.2", "2")],
                                                                        ["2, 2", want.replace("0.3", "4").replace("0.1", "2").replace("0.2", "2")]]}]
    dest = tmp_path / f"custom-u3-{len(folder)}"
    custom_labs.render(spec, dest.name, language, 3, dest)
    assert custom_labs.test_lab(dest) == []
    lab = load_lab(dest)
    answer = next((dest / "solution").rglob(f"bill{ext}"))
    for body, ok in ((other, True), (wrong, False)):
        answer.write_text(code(body))
        assert checker.check_folder(lab, lab.chapters[0].id, dest / "solution", user_id=0).results[0].passed is ok, body
