"""One chapter, one number (25 December): the menu, the course map, the dashboard, Jarvis and the lessons say the same.

A course that opens with a chapter 0 (its first folder or file begins with "00-") counts from 0. In Docker and Kubernetes
the site counted from 1 until then, so "Next, chapter 1" stood at the end of the chapter that the menu called Ch 1."""
import json
import random
import re

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import jarvis, labs
from app.config import get_settings
from app.db import engine, init_db
from app.main import app
from app.models import ChapterProgress, CheckRun, User, utcnow

FROM_ZERO = {"docker-start-to-ship", "kubernetes-from-zero", "spring-boot-first-api"}
# "Next, chapter 5: ...", "Next, Part 2 and chapter 5: ...", "Next, Part 2 starts with chapter 6", "Part 2 begins with chapter 10"
NEXT = re.compile(r"\bNext,[^.:]{0,40}?\bchapter (\d+)|\bPart \d+ (?:begins|starts|opens) with chapter (\d+)")


@pytest.fixture(scope="module")
def client() -> TestClient:
    labs.init_labs(get_settings().LABS_DIR)
    init_db()
    return TestClient(app)


def signup(client: TestClient) -> tuple[dict[str, str], int]:
    r = client.post("/api/auth/signup", json={"username": f"num_{random.randint(0, 10**9)}", "password": "secret123"}).json()
    return {"Authorization": f"Bearer {r['token']}"}, r["user"]["id"]


def test_a_course_with_a_chapter_zero_counts_from_zero_the_others_from_one(client: TestClient):
    zero = set()
    for lab in labs.all_labs():
        numbers = [lab.chapter_number(c.id) for c in lab.chapters]
        assert numbers == list(range(numbers[0], numbers[0] + len(numbers))), lab.id
        if numbers[0] == 0:
            zero.add(lab.id)
            for c in lab.chapters:  # and the number is the one on the chapter's file and folder
                assert c.file.startswith(f"chapters/{lab.chapter_number(c.id):02d}-"), (lab.id, c.file)
                assert (c.folder or c.id).startswith(f"{lab.chapter_number(c.id):02d}-"), (lab.id, c.folder)
    assert zero == FROM_ZERO
    assert labs.get_lab("python-basics").chapter_number("no-such-chapter") == 0


def test_every_next_chapter_line_names_the_number_the_site_shows(client: TestClient):
    wrong, seen = [], 0
    for lab in labs.all_labs():
        for i, c in enumerate(lab.chapters[:-1]):
            shown = lab.chapter_number(lab.chapters[i + 1].id)
            text = " ".join(lab.chapter_markdown(c.id).split())  # a line may break in the middle of the sentence
            for m in NEXT.finditer(text):
                seen += 1
                if int(m.group(1) or m.group(2)) != shown:
                    wrong.append(f"{lab.id}, chapter {lab.chapter_number(c.id)}: \"{m.group(0)}\", but the site calls it {shown}")
    assert seen > 450
    assert not wrong, "\n".join(wrong)


def test_the_pages_the_dashboard_and_jarvis_say_the_same_number(client: TestClient):
    h, uid = signup(client)
    for lab_id in ("docker-start-to-ship", "kubernetes-from-zero", "spring-boot-first-api", "python-basics", "langchain"):
        lab = labs.get_lab(lab_id)
        wanted = [lab.chapter_number(c.id) for c in lab.chapters]
        assert [c["number"] for c in client.get(f"/api/labs/{lab_id}", headers=h).json()["chapters"]] == wanted
        start = client.get(f"/api/me/next?lab={lab_id}", headers=h).json()
        assert (start["chapter_number"], start["chapters"]) == (wanted[0], wanted[-1])
        third = lab.chapters[2]
        client.put(f"/api/labs/{lab_id}/chapters/{third.id}/progress", json={"current_step": 1}, headers=h)
        nxt = client.get("/api/me/next", headers=h).json()
        assert (nxt["lab_id"], nxt["chapter_number"], nxt["chapters"]) == (lab_id, wanted[2], wanted[-1])
        with Session(engine) as s:
            says = jarvis.learner_context(s, s.get(User, uid), lab_id, third.id, 0)
        assert f'Chapter {wanted[2]}: "{third.title}"' in says
    public = client.get("/api/courses/langchain").json()["chapters"]
    assert [c["number"] for c in public] == list(range(1, len(public) + 1))


def test_a_solved_challenge_never_takes_the_place_of_the_course(client: TestClient):
    """The hidden lab `challenges` stood on the Continue card ("chapter 20 of 26") and in the list of courses."""
    h, uid = signup(client)
    course = labs.get_lab("python-basics")
    client.put(f"/api/labs/{course.id}/chapters/{course.chapters[2].id}/progress", json={"current_step": 3}, headers=h)
    d, old = labs.get_lab("challenges"), labs.get_lab("python-collections")
    with Session(engine) as s:
        for lab in (d, old):  # today's challenge, and an old short lab: both solved after the course was read
            ch = lab.chapters[0]
            s.add(ChapterProgress(user_id=uid, lab_id=lab.id, chapter_id=ch.id, updated_at=utcnow(), completed_at=utcnow()))
            s.add(CheckRun(user_id=uid, lab_id=lab.id, chapter_id=ch.id, passed_count=1, total_count=1, output_tail="", duration_ms=1,
                           results_json=json.dumps([{"task": ch.tasks[0].id, "passed": True, "message": ""}])))
        s.commit()
    nxt = client.get("/api/me/next", headers=h).json()
    assert (nxt["kind"], nxt["lab_id"], nxt["chapter_number"], nxt["step"]) == ("continue", course.id, 3, 4)
    with Session(engine) as s:
        user = s.get(User, uid)
        assert jarvis.last_course_place(s, uid).lab_id == course.id
        assert course.title in jarvis.welcome(s, user, force=True).line
    listed = {x["id"]: x["listed"] for x in client.get("/api/labs", headers=h).json()}
    assert "challenges" not in listed  # it has a page of its own
    assert listed[old.id] is False and listed[course.id] is True  # shown to who worked in it, not counted
    assert sum(listed.values()) == sum(lab.listed for lab in labs.all_labs())
