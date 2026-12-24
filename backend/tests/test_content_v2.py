"""Content format v2: lab.yaml v2 fields, unbuilt features, answer redaction, predict and outline routes,
@@METRIC parsing, and solution privacy."""
import json
import random
import shutil
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app import containers, labs
from app.checker import parse_metrics, parse_results
from app.config import get_settings
from app.db import init_db
from app.labs import LabError, load_lab, load_labs
from app.main import app

LABS_DIR = Path(__file__).resolve().parents[2] / "labs"
LAB, CH = "python-basics", "01-functions"

def _ch1_steps():
    """Python from zero, chapter 1, parsed from its file: tests find steps by type, not by number, so the
    lesson can grow (a history step, more examples) without breaking them."""
    from pathlib import Path

    from app.lessons import parse_steps

    return parse_steps((Path(__file__).resolve().parents[2] / "labs/python-basics/chapters/02-functions.md").read_text())

PREDICT_STEP = next(i for i, s in enumerate(_ch1_steps()) if s.type == "predict")  # "Guess first"
EXPLAIN_TEXT = "Python's special value"


@pytest.fixture
def lab_copy(tmp_path: Path) -> Path:
    dst = tmp_path / LAB
    shutil.copytree(LABS_DIR / LAB, dst)
    return dst


def edit(folder: Path, fn) -> None:
    data = yaml.safe_load((folder / "lab.yaml").read_text())
    fn(data)
    (folder / "lab.yaml").write_text(yaml.safe_dump(data))


# ---------- lab.yaml v2 ----------


def test_v1_defaults(lab_copy: Path):
    """A lab.yaml without any v2 key still loads, with v2 defaults."""
    def to_v1(d):
        for k in ("version", "subtitle", "track", "tags", "level", "estimated_minutes", "story"):
            d.pop(k, None)  # a lab may have no story (plain beginner courses)
        for c in d["chapters"]:
            c.pop("minutes")

    edit(lab_copy, to_v1)
    lab = load_lab(lab_copy)
    assert lab.version == 1 and lab.level is None and lab.story is None
    assert (lab.track, lab.free_chapters, lab.services, lab.check.mode, lab.runtime) == ("languages", 2, [], "fresh", "default")
    assert all(t.xp == 20 for c in lab.chapters for t in c.tasks)


def test_v2_catalog_fields(lab_copy: Path):
    def v2(d):
        d.update(
            version=2,
            subtitle="Fix real bugs",
            track="frameworks",
            tags=["python", "fastapi"],
            level="intermediate",
            estimated_minutes=240,
            free_chapters=1,
            prerequisites=["java-basics"],
            story={"company": "Dosa Counter", "character": {"name": "Meera", "role": "CTO"}, "pitch": "Lunch rush."},
        )
        del d["description"], d["language"]
        d["chapters"][0]["minutes"] = 15

    edit(lab_copy, v2)
    lab = load_lab(lab_copy)
    assert lab.track == "frameworks" and lab.level == "intermediate" and lab.story and lab.story.character
    assert lab.description == "Fix real bugs" and lab.language == "python"  # filled from subtitle and tags
    assert lab.chapters[0].minutes == 15


def test_bad_track(lab_copy: Path):
    edit(lab_copy, lambda d: d.update(track="cooking"))
    with pytest.raises(LabError, match="track"):
        load_lab(lab_copy)


@pytest.mark.parametrize(
    "change, phase",
    [
        (lambda d: d.update(runtime="gvisor"), "runtime: gvisor needs Phase F"),
        (lambda d: d["resources"].update(disk_mb=1024), "disk_mb needs Phase H"),
        (lambda d: d["workspace"].update(sudo=True), "sudo needs Phase F"),
    ],
)
def test_unbuilt_features_are_refused(lab_copy: Path, change, phase: str):
    edit(lab_copy, change)
    with pytest.raises(LabError, match=phase):
        load_lab(lab_copy)


def test_phase_d_features_load(lab_copy: Path):
    def d(data):
        data["resources"] = "m"
        data["services"] = [{"name": "db", "image": "postgres:16", "ready": ["pg_isready"], "data": "/var/lib/postgresql/data"}]
        data["preview"] = [{"name": "App", "port": 8000}]
        data["workspace"].update(network="lab", env={"PGHOST": "db"})
        data["check"].update(mode="live")
        data["chapters"][0].update(setup=["bash", "/lab/setup/01.sh"])

    edit(lab_copy, d)
    lab = load_lab(lab_copy)
    assert (lab.resources.cpus, lab.resources.memory, lab.resources.pids_limit) == (2, "2g", 1024)
    assert lab.uses_lab_network and lab.services[0].user == "1000:1000"


@pytest.mark.parametrize(
    "change, match",
    [
        (lambda d: d.update(resources="xxl"), "unknown tier"),
        (lambda d: d.update(services=[{"name": "workspace", "image": "redis:7"}]), "bad service name"),
        (lambda d: d.update(services=[{"name": "db", "image": "x"}, {"name": "db", "image": "y"}]), "duplicate service"),
        (lambda d: d.update(services=[{"name": "db", "image": "x", "cap_add": ["SYS_ADMIN"]}]), "cap_add may only"),
        (lambda d: d.update(services=[{"name": "db", "image": "x", "cap_add": ["CHOWN"]}]), "only allowed with user: default"),
        # The copied lab runs on its private network since 5 December; these two need Docker's own network to fail.
        (lambda d: (d["workspace"].update(network="bridge", packages=[]), d["check"].update(mode="live")), "live needs services"),
        (lambda d: d["workspace"].update(network="bridge", packages=[], network_egress=True), "network_egress only applies"),
        (lambda d: d["chapters"][0].update(setup=["x"], setup_target="db"), "is not a service"),
        (lambda d: d["chapters"][0].update(setup=["x"], setup_user="admin"), "setup_user"),
    ],
)
def test_bad_phase_d_config(lab_copy: Path, change, match: str):
    edit(lab_copy, change)
    with pytest.raises(LabError, match=match):
        load_lab(lab_copy)


def test_llm_labs_load_and_get_a_lab_network(lab_copy: Path):
    edit(lab_copy, lambda d: d.update(llm={"enabled": True}))
    lab = load_lab(lab_copy)
    assert lab.llm.enabled and lab.uses_lab_network  # the gateway relay lives on the lab network


def test_engine_fields_at_defaults_are_fine(lab_copy: Path):
    edit(lab_copy, lambda d: d.update(runtime="default", llm={"enabled": False}, services=[], preview=[]))
    load_lab(lab_copy)


# ---------- @@METRIC ----------


def test_parse_metrics():
    logs = "\n".join(
        [
            '@@METRIC {"name": "p95_ms", "value": 1840, "target": 200, "better": "lower"}',
            "@@METRIC not json",
            '@@METRIC {"name": "rps", "value": 90}',
            '@@METRIC {"name": "p95_ms", "value": 150, "target": 200, "better": "lower"}',
            '@@METRIC {"name": "bad", "value": "fast"}',
        ]
    )
    assert [(m.name, m.value) for m in parse_metrics(logs)] == [("p95_ms", 150), ("rps", 90)]


def test_a_result_with_lists_or_tables_keeps_its_message():
    """A check that sent a list as expected or actual lost its whole result, and the learner read "Check could not finish"
    (Linux, Docker and Kubernetes, until 24 December)."""
    lab = load_lab(LABS_DIR / LAB)
    first = lab.chapter(CH).tasks[0].id

    def one(**values) -> object:
        line = json.dumps({"task": first, "passed": False, "message": "Two files are missing.", **values}, ensure_ascii=False)
        return parse_results(f"@@RESULT {line}\n", lab, CH)[0]

    r = one(expected=["a.pdf", "b.pdf"], actual=[])
    assert (r.message, r.expected, r.actual) == ("Two files are missing.", "a.pdf, b.pdf", "nothing")
    r = one(expected={"city": "Varunpur", "refresh_s": 5}, actual=[{"port": 80}, None, True])
    assert (r.expected, r.actual) == ("city: Varunpur, refresh_s: 5", '{"port": 80}, None, true')
    r = one(expected=1.5, actual=None)
    assert (r.expected, r.actual) == ("1.5", None)
    assert one(message=["one", "two"]).message == "one, two" and one(message=None).message == ""


def test_a_result_is_found_behind_text_the_learner_left_open():
    """print(x, end=" ") or process.stdout.write in the learner's code: the result then does not start its line. Right code
    was refused for that. A line separator inside a message (JavaScript does not escape it) must not cut the result either."""
    lab = load_lab(LABS_DIR / LAB)
    first, second = (t.id for t in lab.chapter(CH).tasks[:2])
    logs = (f'5 10 @@RESULT {{"task": "{first}", "passed": true, "message": "ok"}}\r\n'
            f'@@RESULT {{"task": "{second}", "passed": true, "message": "two\u2028lines"}}\n'
            '99% @@METRIC {"name": "rps", "value": 90}')
    assert [r.passed for r in parse_results(logs, lab, CH)][:2] == [True, True]
    assert [m.name for m in parse_metrics(logs)] == ["rps"]
    # A failure still wins over a "passed" line that the learner's own code printed.
    logs += f'\nx @@RESULT {{"task": "{first}", "passed": false, "message": "no"}}'
    assert not parse_results(logs, lab, CH)[0].passed


def test_a_long_message_reaches_the_learner_whole():
    """Messages were cut after 500 characters, in the middle of the sentence that said what to do (24 December). A limit
    stays, for a check that prints a whole file."""
    lab = load_lab(LABS_DIR / LAB)
    task = lab.chapter(CH).tasks[0].id

    def one(size: int):
        long = "x" * (size - 5) + " end."
        line = json.dumps({"task": task, "passed": False, "message": long, "expected": long, "actual": long})
        return parse_results(f"@@RESULT {line}\n", lab, CH)[0]

    r = one(900)
    assert all(text.endswith(" end.") for text in (r.message, r.expected, r.actual))
    r = one(9000)
    assert (len(r.message), len(r.expected), len(r.actual)) == (2000, 1000, 1000)


# ---------- routes ----------


@pytest.fixture(scope="module")
def client() -> TestClient:
    labs.init_labs(get_settings().LABS_DIR)
    init_db()
    return TestClient(app)


def auth(client: TestClient) -> dict:
    r = client.post("/api/auth/signup", json={"username": f"v2u{random.randint(0, 10**9)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_lab_list_has_catalog_fields(client: TestClient):
    lab = next(x for x in client.get("/api/labs", headers=auth(client)).json() if x["id"] == LAB)
    assert lab["track"] == "languages" and lab["level"] == "beginner" and lab["estimated_minutes"] >= 15


def test_predict_answer_is_not_in_the_chapter(client: TestClient):
    body = client.get(f"/api/labs/{LAB}/chapters/{CH}", headers=auth(client)).json()
    predict = body["steps"][PREDICT_STEP]["predict"]
    assert set(predict) == {"question", "options"}
    assert "[x]" not in body["markdown"] and "[X]" not in body["markdown"]
    assert EXPLAIN_TEXT not in body["markdown"] and EXPLAIN_TEXT not in str(body["steps"])
    assert "- [ ] `None`" in body["markdown"]  # the option itself is still there, unticked


def test_outline(client: TestClient):
    out = client.get(f"/api/labs/{LAB}/chapters/{CH}/outline", headers=auth(client)).json()
    assert out["steps"][0] == {"type": "story", "title": "Why does every program have functions?", "task": None}
    assert [s["task"] for s in out["steps"] if s["type"] == "task"] == ["greet", "add", "is_even"]
    assert out["steps"][1] == {"type": "concept", "title": "A function: a name for some instructions", "task": None}
    assert len(out["steps"]) == len(_ch1_steps())
    client.cookies.clear()  # a visitor: no login cookie either (the client kept the one signup set)
    assert client.get(f"/api/labs/{LAB}/chapters/{CH}/outline").status_code == 401


def test_predict_flow(client: TestClient):
    h = auth(client)
    url = f"/api/labs/{LAB}/chapters/{CH}/predict"
    wrong = client.post(url, json={"step": PREDICT_STEP, "choice": 3}, headers=h).json()
    assert wrong == {"wrong": [3], "solved": False, "answer": None, "explain": None, "xp_awarded": []}
    right = client.post(url, json={"step": PREDICT_STEP, "choice": 2}, headers=h).json()
    assert right["solved"] and right["answer"] == 2 and EXPLAIN_TEXT in right["explain"] and right["wrong"] == [3]
    # Remembered for a reload, and only for this user.
    progress = client.get(f"/api/labs/{LAB}/chapters/{CH}/progress", headers=h).json()
    assert progress["predicts"][str(PREDICT_STEP)]["solved"] is True
    assert client.get(f"/api/labs/{LAB}/chapters/{CH}/progress", headers=auth(client)).json()["predicts"] == {}


def test_a_wrong_pick_from_before_never_switches_off_todays_right_option(client: TestClient):
    """A release may put a question's options in another order (24 December: many answers had always been the longest
    option). Stored picks are places in the list, so an old wrong pick can now point at the right answer."""
    from sqlmodel import Session

    from app.db import engine
    from app.models import PredictAnswer

    h = auth(client)
    uid = client.get("/api/me", headers=h).json()["id"]
    answer = _ch1_steps()[PREDICT_STEP].predict.answer
    other = next(i for i in range(4) if i != answer)
    with Session(engine) as s:
        for choice in (answer, other):
            s.add(PredictAnswer(user_id=uid, lab_id=LAB, chapter_id=CH, step_index=PREDICT_STEP, choice=choice, correct=False))
        s.commit()
    progress = client.get(f"/api/labs/{LAB}/chapters/{CH}/progress", headers=h).json()
    assert progress["predicts"][str(PREDICT_STEP)]["wrong"] == [other]
    r = client.post(f"/api/labs/{LAB}/chapters/{CH}/predict", json={"step": PREDICT_STEP, "choice": answer}, headers=h).json()
    assert r["solved"] is True


def test_predict_bad_input(client: TestClient):
    h = auth(client)
    url = f"/api/labs/{LAB}/chapters/{CH}/predict"
    assert client.post(url, json={"step": 0, "choice": 0}, headers=h).status_code == 404  # a story step
    assert client.post(url, json={"step": 99, "choice": 0}, headers=h).status_code == 404
    assert client.post(url, json={"step": PREDICT_STEP, "choice": 9}, headers=h).status_code == 422
    assert client.post(url, json={"step": PREDICT_STEP, "choice": -1}, headers=h).status_code == 422
    assert client.post(f"/api/labs/{LAB}/chapters/nope/predict", json={"step": 2, "choice": 0}, headers=h).status_code == 404
    client.cookies.clear()  # a visitor: no login cookie either (the client kept the one signup set)
    assert client.post(url, json={"step": PREDICT_STEP, "choice": 2}).status_code == 401


# ---------- solution privacy ----------


def test_solution_is_never_seeded(tmp_path: Path):
    for lab in load_labs(LABS_DIR).values():
        folder = tmp_path / lab.id
        folder.mkdir()
        containers.seed(lab, folder)
        seeded = {p.relative_to(folder) for p in folder.rglob("*")}
        assert seeded == {p.relative_to(lab.starter_dir) for p in lab.starter_dir.rglob("*")}
        # Solution files that differ from the starter (the actual answers) never reach a workspace.
        for f in (lab.root / "solution").rglob("*"):
            rel = f.relative_to(lab.root / "solution")
            starter = lab.starter_dir / rel
            if not f.is_file() or (starter.is_file() and starter.read_bytes() == f.read_bytes()):
                continue
            seeded_file = folder / rel
            assert not seeded_file.is_file() or seeded_file.read_bytes() != f.read_bytes(), f"{lab.id}: solution {rel} seeded"


def test_solution_and_tests_stay_out_of_images():
    for lab in load_labs(LABS_DIR).values():
        ignored = (lab.root / ".dockerignore").read_text().split()
        assert "solution/" in ignored and "tests/" in ignored, lab.id


def test_no_route_serves_solution_files(client: TestClient):
    h = auth(client)
    lab = labs.get_lab(LAB)
    solution_text = (lab.root / "solution" / "02-functions" / "greet.py").read_text().strip().splitlines()[-1].strip()
    for path in ["", "/chapters/01-functions", "/chapters/01-functions/outline", "/chapters/01-functions/progress"]:
        assert solution_text not in client.get(f"/api/labs/{LAB}{path}", headers=h).text


def test_public_catalog_needs_no_login_and_leaks_nothing(client: TestClient):
    r = client.get("/api/catalog")
    assert r.status_code == 200
    by_id = {lab["id"]: lab for lab in r.json()}
    assert {"python-basics", "java-basics", "sql-from-zero"} <= set(by_id)
    assert not any(lab.id in by_id for lab in labs.all_labs() if not lab.listed)  # unlisted labs stay out
    assert set(by_id["python-basics"]) == {"id", "title", "subtitle", "track", "tags", "level", "estimated_minutes", "chapter_count", "cover_url", "cover_credit", "parts"}
    # The part names, in order, for the home page's course details (owner, 27 November); names only.
    fde = by_id.get("forward-deployed-engineer")
    if fde:
        assert fde["parts"][:2] == ["The role", "The customer's data"] and len(fde["parts"]) == 6
    lab = labs.get_lab("python-basics")
    hidden = [h for c in lab.chapters for t in c.tasks for h in t.hints]
    hidden += [(lab.root / "solution" / "02-functions" / "greet.py").read_text().strip().splitlines()[-1].strip(), "chapters/", "@@RESULT"]
    for text in hidden:
        assert text not in r.text


def test_public_course_page_only_for_ai_courses_and_titles_only(client: TestClient):
    # Owner, 27 November: the AI courses' intro pages (skill map included) open for visitors; other courses do not.
    ai = [lab for lab in labs.all_labs() if lab.track == "ai"]
    assert ai, "the AI courses are loaded"
    lab = ai[0]
    r = client.get(f"/api/courses/{lab.id}")  # no login
    assert r.status_code == 200
    body = r.json()
    assert body["access"] == "locked" and body["progress"] == {"passed_tasks": 0, "total_tasks": lab.task_count}
    assert [c["id"] for c in body["chapters"]] == [c.id for c in lab.chapters]
    assert any(c["topics"] for c in body["chapters"])  # the skill map's subtopics
    for c in body["chapters"]:
        for t in c["tasks"]:
            assert t["passed"] is None and t["examples"] == [] and t["hint_count"] == 0
    hidden = [h for c in lab.chapters for t in c.tasks for h in t.hints] + ["@@RESULT", ":::step"]
    for text in hidden:
        assert text not in r.text
    assert client.get("/api/courses/python-basics").status_code == 404
    assert client.get("/api/courses/no-such-lab").status_code == 404


# ---------- cover images ----------


def test_cover_validation(lab_copy: Path):
    (lab_copy / "cover.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    edit(lab_copy, lambda d: d.update(cover="cover.svg"))
    assert load_lab(lab_copy).cover == "cover.svg"
    for bad, match in [("nope.png", "cover image missing"), ("../../etc/passwd", "cover image missing"), ("lab.yaml", "cover must be")]:
        edit(lab_copy, lambda d: d.update(cover=bad))
        with pytest.raises(LabError, match=match):
            load_lab(lab_copy)
    (lab_copy / "big.png").write_bytes(b"x" * (600 * 1024))
    edit(lab_copy, lambda d: d.update(cover="big.png"))
    with pytest.raises(LabError, match="larger than"):
        load_lab(lab_copy)


def test_cover_route(client: TestClient):
    lab = labs.get_lab("python-basics")
    assert lab.cover  # the lab ships its own cover
    r = client.get("/api/labs/python-basics/cover")  # public, no login
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml")
    assert "sandbox" in r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"
    by_id = {x["id"]: x for x in client.get("/api/catalog").json()}
    url = by_id["python-basics"]["cover_url"]
    assert url.startswith("/api/labs/python-basics/cover?v=")  # versioned: a new cover skips the browser cache
    assert client.get(url).status_code == 200
    saved = lab.cover
    try:
        lab.cover = None  # a lab without its own image: no route, the UI draws a cover
        assert client.get("/api/labs/python-basics/cover").status_code == 404
    finally:
        lab.cover = saved


def test_an_unlisted_lab_stays_only_for_learners_with_progress(client: TestClient, monkeypatch):
    # listed: false (owner, 29 November): left out of the list and the catalog, kept for anyone who passed a task.
    from app.routers import lab_routes
    lab = labs.get_lab("python-basics")
    monkeypatch.setattr(lab, "listed", False)
    h = auth(client)
    assert "python-basics" not in {x["id"] for x in client.get("/api/labs", headers=h).json()}
    assert "python-basics" not in {x["id"] for x in client.get("/api/catalog").json()}
    assert client.get("/api/labs/python-basics", headers=h).status_code == 200  # its pages still open
    real = lab_routes.task_states
    monkeypatch.setattr(lab_routes, "task_states", lambda s, u, l: {"first": True} if l.id == "python-basics" else real(s, u, l))
    assert "python-basics" in {x["id"] for x in client.get("/api/labs", headers=h).json()}


def test_a_check_that_runs_out_of_time_says_which_task_was_fine():
    """Before 24 December every task of the chapter read "Timed out", also the one the learner had solved."""
    from app.checker import FINE_SO_FAR, NEVER_ENDED, NO_RESULT, TaskResult, _out_of_time

    late = "Timed out after 60 seconds, before this task was finished."
    fine = TaskResult(task="a", title="A", passed=True, message="Good.")
    wrong = TaskResult(task="b", title="B", passed=False, message="The total is wrong.", expected="3", actual="4")
    never = TaskResult(task="c", title="C", passed=False, message=NO_RESULT)
    a, b, c = _out_of_time([fine, wrong, never], late)
    assert not a.passed and a.message == FINE_SO_FAR  # a run that was stopped never gives a pass
    assert (b.message, b.expected) == ("The total is wrong.", "3")
    assert c.message == late
    only = _out_of_time([fine, fine], late)  # right answers, and a timer or thread that never ends
    assert [(r.passed, r.message) for r in only] == [(False, NEVER_ENDED)] * 2
