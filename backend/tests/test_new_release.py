"""A release changes a course that learners have already started: their untouched files become today's, their own work
stays, and database files of an older Postgres make room for a new database."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import containers, jobs, limits, services
from app.config import get_settings

TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture
def lab(tmp_path: Path) -> SimpleNamespace:
    starter = tmp_path / "labs" / "demo" / "starter"
    (starter / "01-first").mkdir(parents=True)
    (starter / "01-first" / "pom.xml").write_text("<version>4.2.1</version>\n")
    (starter / "01-first" / "App.java").write_text("// TODO (task hello): greet, version 2\n")
    (starter / "readme.txt").write_text("the same as always\n")
    return SimpleNamespace(id="demo", starter_dir=starter)


def _history(lab: SimpleNamespace, earlier: dict[str, list[str]]) -> None:
    data = {lab.id: {rel: [containers.file_id(text.encode()) for text in texts] for rel, texts in earlier.items()},
            containers.HISTORY_TEXTS: {containers.file_id(t.encode()): t for rel, texts in earlier.items() if Path(rel).name in containers.BUILD_FILES for t in texts}}
    (lab.starter_dir.parent.parent / containers.HISTORY_FILE).write_text(json.dumps(data))
    containers._history_cached.cache_clear()


def _learner(tmp_path: Path, files: dict[str, str]) -> SimpleNamespace:
    folder = tmp_path / "volumes" / "u12345678" / "demo"
    for rel, text in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(text)
    return SimpleNamespace(volume_path=str(folder), container_name=f"lab-u12345678-demo-{time.time_ns()}")


def test_file_ids_are_gits_own(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hello\n")
    git = subprocess.run(["git", "hash-object", "--no-filters", str(f)], capture_output=True, text=True, check=True).stdout.strip()
    assert containers.file_id(f.read_bytes()) == git


def test_untouched_files_become_todays_and_changed_ones_stay(tmp_path, lab):
    _history(lab, {"01-first/pom.xml": ["<version>3.4.1</version>\n", "<version>4.2.0</version>\n"],
                   "01-first/App.java": ["// TODO: greet\n"]})
    ws = _learner(tmp_path, {"01-first/pom.xml": "<version>3.4.1</version>\n", "01-first/App.java": "// my own answer\n",
                             "readme.txt": "the same as always\n", "notes.txt": "mine\n"})
    folder = Path(ws.volume_path)
    assert containers.refresh_untouched(lab, ws) == ["01-first/pom.xml"]
    assert (folder / "01-first/pom.xml").read_text() == "<version>4.2.1</version>\n"
    assert (folder / "01-first/App.java").read_text() == "// my own answer\n"
    assert (folder / "notes.txt").read_text() == "mine\n"

    # Once per release: a file the learner sets back to the old version on purpose stays as they want it.
    (folder / "01-first/pom.xml").write_text("<version>3.4.1</version>\n")
    assert containers.refresh_untouched(lab, ws) == []
    assert (folder / "01-first/pom.xml").read_text() == "<version>3.4.1</version>\n"


POM = "<parent>\n  <version>{v}</version>\n</parent>\n<java.version>{j}</java.version>\n<dependencies>\n  <web/>\n{mine}</dependencies>\n"


def test_a_build_file_with_the_learners_own_library_gets_todays_versions(tmp_path, lab):
    """Spring Boot, chapter 2: the task adds a library to pom.xml. The old Spring Boot is not in the new image."""
    (lab.starter_dir / "01-first/pom.xml").write_text(POM.format(v="4.2.1", j="25", mine=""))
    _history(lab, {"01-first/pom.xml": [POM.format(v="3.4.1", j="21", mine=""), POM.format(v="4.2.0", j="21", mine="")]})
    ws = _learner(tmp_path, {"01-first/pom.xml": POM.format(v="4.2.0", j="21", mine="  <actuator/>\n")})
    assert containers.refresh_untouched(lab, ws) == ["01-first/pom.xml"]
    assert (Path(ws.volume_path) / "01-first/pom.xml").read_text() == POM.format(v="4.2.1", j="25", mine="  <actuator/>\n")


def test_a_build_file_changed_in_the_same_place_stays_the_learners(tmp_path, lab):
    (lab.starter_dir / "01-first/pom.xml").write_text(POM.format(v="4.2.1", j="25", mine=""))
    _history(lab, {"01-first/pom.xml": [POM.format(v="4.2.0", j="21", mine="")]})
    own = POM.format(v="4.1.9", j="17", mine="  <actuator/>\n")
    ws = _learner(tmp_path, {"01-first/pom.xml": own})
    assert containers.refresh_untouched(lab, ws) == []
    assert (Path(ws.volume_path) / "01-first/pom.xml").read_text() == own


def test_a_chapter_with_the_learners_own_work_keeps_all_its_sources(tmp_path, lab):
    """MCP in production: today's RollbackDrafts.java called a method that the learner's own ApprovalStore.java, which the
    release had changed too, did not have. The finished project no longer compiled."""
    s = lab.starter_dir
    for ch in ("01-first", "02-second"):
        (s / ch).mkdir(exist_ok=True)
        (s / ch / "pom.xml").write_text("<version>4.2.1</version>\n")
        (s / ch / "App.java").write_text("// TODO (task hello): greet, version 2\n")
        (s / ch / "Helper.java").write_text("hello(name, language);\n")
    (s / "tool.sh").write_text("echo today\n")
    old = {"pom.xml": ["<version>4.2.0</version>\n"], "App.java": ["// TODO: greet\n"], "Helper.java": ["hello(name);\n"]}
    _history(lab, {f"{ch}/{f}": texts for ch in ("01-first", "02-second") for f, texts in old.items()} | {"tool.sh": ["echo before\n"]})
    ws = _learner(tmp_path, {"tool.sh": "echo before\n"} | {f"{ch}/{f}": texts[0] for ch in ("01-first", "02-second") for f, texts in old.items()}
                  | {"01-first/App.java": "void hello(String name) { }  // my own answer\n"})
    folder = Path(ws.volume_path)
    # Chapter 1 has their own work: only its versions move on. Chapter 2 and the files outside the chapters: all of today.
    assert containers.refresh_untouched(lab, ws) == ["01-first/pom.xml", "02-second/App.java", "02-second/Helper.java", "02-second/pom.xml", "tool.sh"]
    assert (folder / "01-first/Helper.java").read_text() == "hello(name);\n"
    assert (folder / "01-first/App.java").read_text() == "void hello(String name) { }  // my own answer\n"
    assert (folder / "02-second/Helper.java").read_text() == "hello(name, language);\n"


def test_one_changed_source_is_enough_and_a_changed_build_file_is_not(tmp_path, lab):
    _history(lab, {"01-first/App.java": ["// TODO: greet\n"], "01-first/pom.xml": ["<version>4.2.0</version>\n"]})
    (lab.starter_dir / "01-first/Notes.java").write_text("// ours\n")  # the same in every release: the history does not name it
    before = {"01-first/App.java": "// TODO: greet\n", "01-first/Notes.java": "// ours\n", "01-first/pom.xml": "<version>4.2.0</version>\n"}
    ws = _learner(tmp_path / "a", before | {"01-first/Notes.java": "// the learner's\n"})
    assert containers.refresh_untouched(lab, ws) == ["01-first/pom.xml"]
    ws = _learner(tmp_path / "b", before | {"01-first/pom.xml": "<version>4.0.0</version>\n"})
    assert containers.refresh_untouched(lab, ws) == ["01-first/App.java"]


@pytest.mark.parametrize("test_file", ["src/test/java/AppTest.java", "tests/test_app.py", "test_app.py", "app_test.go", "app.test.js"])
def test_the_learners_own_tests_hold_no_source_back(tmp_path, lab, test_file):
    """MCP servers, chapter 11: the Check runs the learner's tests on a faulty source of today, which must fit the project."""
    own = lab.starter_dir / "01-first" / test_file
    own.parent.mkdir(parents=True, exist_ok=True)
    own.write_text("// TODO (task own_tests): version 2\n")
    _history(lab, {"01-first/App.java": ["// TODO: greet\n"], f"01-first/{test_file}": ["// TODO: write tests\n"]})
    ws = _learner(tmp_path, {"01-first/App.java": "// TODO: greet\n", f"01-first/{test_file}": "// my own tests\n", "01-first/pom.xml": "<version>4.2.1</version>\n"})
    assert containers.refresh_untouched(lab, ws) == ["01-first/App.java"]
    assert (Path(ws.volume_path) / "01-first" / test_file).read_text() == "// my own tests\n"


@pytest.mark.parametrize("mode", [0o444, 0o000])
def test_a_file_closed_with_chmod_does_not_lock_the_lab(tmp_path, lab, mode):
    """The Linux course teaches chmod. The first visit after a release stopped at such a file with a server error, and so did
    every visit after it, Reset lab included (found on 25 December, before the release)."""
    _history(lab, {"01-first/App.java": ["// TODO: greet\n"], "01-first/pom.xml": ["<version>4.2.0</version>\n"], "readme.txt": ["before\n"]})
    ws = _learner(tmp_path, {"01-first/App.java": "// TODO: greet\n", "01-first/pom.xml": "<version>4.2.0</version>\n", "readme.txt": "before\n"})
    folder = Path(ws.volume_path)
    (folder / "01-first/App.java").chmod(mode)
    fresh = containers.refresh_untouched(lab, ws)
    assert "readme.txt" in fresh and "01-first/pom.xml" in fresh and "01-first/App.java" not in fresh
    (folder / "01-first/App.java").chmod(0o644)
    assert (folder / "01-first/App.java").read_text() == "// TODO: greet\n"
    assert containers.refresh_untouched(lab, ws) == []  # looked at once, not at every visit


def test_a_closed_folder_does_not_stop_the_new_files(tmp_path, lab, monkeypatch):
    ws = _learner(tmp_path, {"readme.txt": "the same as always\n"})
    folder = Path(ws.volume_path)
    (folder / "01-first").mkdir()
    (folder / "01-first").chmod(0o555)
    monkeypatch.setattr(containers, "visible_files", lambda lab, upto: containers.starter_files(lab))
    (lab.starter_dir / "02-second").mkdir()
    (lab.starter_dir / "02-second/App.java").write_text("// new\n")
    containers._starter_files_cached.cache_clear()
    try:
        assert containers.top_up(lab, ws) == ["02-second/App.java"]
        assert containers.top_up(lab, ws) == []
    finally:
        (folder / "01-first").chmod(0o755)
        containers._starter_files_cached.cache_clear()


def test_a_deleted_or_linked_file_is_left_alone(tmp_path, lab):
    _history(lab, {"01-first/pom.xml": ["old\n"], "01-first/App.java": ["old\n"]})
    ws = _learner(tmp_path, {"readme.txt": "the same as always\n"})
    folder, outside = Path(ws.volume_path), tmp_path / "outside"
    outside.mkdir()
    (outside / "App.java").write_text("old\n")
    (folder / "01-first").symlink_to(outside)  # a folder that leads out of the workspace
    assert containers.refresh_untouched(lab, ws) == []
    assert (outside / "App.java").read_text() == "old\n"
    assert not (outside / "pom.xml").exists()


def test_without_a_history_file_nothing_is_replaced(tmp_path, lab):
    containers._history_cached.cache_clear()
    ws = _learner(tmp_path, {"01-first/pom.xml": "<version>3.4.1</version>\n"})
    assert containers.refresh_untouched(lab, ws) == []
    assert (Path(ws.volume_path) / "01-first/pom.xml").read_text() == "<version>3.4.1</version>\n"


def test_the_history_comes_from_every_earlier_commit(tmp_path):
    sys.path.insert(0, str(TOOLS))
    try:
        import labbox_cli as cli
    finally:
        sys.path.remove(str(TOOLS))
    repo, env = tmp_path / "repo", {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
    f = repo / "labs" / "demo" / "starter" / "01-first" / "häuser.txt"
    f.parent.mkdir(parents=True)

    def commit(text: str) -> str:
        f.write_text(text)
        (f.parent / "same.txt").write_text("never changes\n")
        (repo / "labs" / "demo" / "lesson.md").write_text(text)
        subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True)
        subprocess.run(["git", "commit", "-qm", "x"], cwd=repo, env=env, check=True)
        return containers.file_id(f.read_bytes())

    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    one, two, _ = commit("one\n"), commit("two\n"), commit("three\n")
    assert cli.starter_history(repo) == {"demo": {"01-first/häuser.txt": sorted([one, two])}}

    # Old build files come with their text, so that today's versions can be merged into a learner's own.
    f = f.with_name("pom.xml")
    old, _ = commit("<version>4.2.0</version>\n"), commit("<version>4.2.1</version>\n")
    found = cli.starter_history(repo)
    assert found["demo"]["01-first/pom.xml"] == [old] and found[containers.HISTORY_TEXTS] == {old: "<version>4.2.0</version>\n"}


# ---------- today's files for a chapter that somebody began before the release ----------


def _half_done(tmp_path: Path) -> tuple[SimpleNamespace, SimpleNamespace, Path]:
    """The learner has worked in App.java; Store.java, which they never touched, is of an earlier release."""
    starter = tmp_path / "labs" / "demo" / "starter"
    (starter / "03-trips").mkdir(parents=True)
    (starter / "03-trips" / "App.java").write_text("// TODO (task hello): with the new store\n")
    (starter / "03-trips" / "Store.java").write_text("class Store { Store(Folder shared) {} }\n")
    lab = SimpleNamespace(id="demo", starter_dir=starter)
    _history(lab, {"03-trips/App.java": ["// TODO: hello\n"], "03-trips/Store.java": ["class Store {}\n"]})
    ws = _learner(tmp_path, {"03-trips/App.java": "// my own work\n", "03-trips/Store.java": "class Store {}\n", "notes.txt": "mine\n"})
    return lab, ws, Path(ws.volume_path)


def test_a_chapter_with_files_of_before_begins_again_and_nothing_is_lost(tmp_path):
    lab, ws, folder = _half_done(tmp_path)
    assert containers.refresh_untouched(lab, ws) == []
    assert containers.kept_back(folder) == {"03-trips": ["03-trips/Store.java"]}
    assert containers.fresh_chapter(lab, ws, "03-trips") == "before/03-trips"
    assert (folder / "before/03-trips/App.java").read_text() == "// my own work\n" and (folder / "before/03-trips/Store.java").is_file()
    assert (folder / "03-trips/App.java").read_text() == "// TODO (task hello): with the new store\n"
    assert (folder / "03-trips/Store.java").read_text() == "class Store { Store(Folder shared) {} }\n"
    assert (folder / "notes.txt").read_text() == "mine\n" and containers.kept_back(folder) == {}
    (folder / "03-trips/App.java").write_text("// second try\n")
    assert containers.fresh_chapter(lab, ws, "03-trips") == "before/03-trips-2"
    assert (folder / "before/03-trips-2/App.java").read_text() == "// second try\n" and (folder / "before/03-trips/App.java").read_text() == "// my own work\n"


def test_a_chapter_that_the_release_brought_up_to_date_has_no_older_files(tmp_path):
    lab, ws, folder = _half_done(tmp_path)
    (folder / "03-trips/App.java").write_text("// TODO: hello\n")  # not touched either
    assert containers.refresh_untouched(lab, ws) == ["03-trips/App.java", "03-trips/Store.java"]
    assert containers.kept_back(folder) == {}


def test_a_folder_never_moves_out_of_the_lab(tmp_path):
    from fastapi import HTTPException

    lab, ws, folder = _half_done(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (folder / "before").symlink_to(outside)
    with pytest.raises(HTTPException) as e:
        containers.fresh_chapter(lab, ws, "03-trips")
    assert e.value.status_code == 409 and list(outside.iterdir()) == []
    assert (folder / "03-trips/App.java").read_text() == "// my own work\n"
    with pytest.raises(HTTPException):  # no folder of any chapter
        containers.fresh_chapter(lab, ws, "notes.txt")


def test_the_page_hears_of_older_files_and_asks_for_todays():
    import random

    from fastapi.testclient import TestClient

    from app.labs import get_lab
    from app.main import app

    with TestClient(app) as api:
        r = api.post("/api/auth/signup", json={"username": f"older{random.randint(0, 10**8)}", "password": "secret123"}).json()
        h, uid, lab = {"Authorization": f"Bearer {r['token']}"}, r["user"]["id"], get_lab("python-basics")
        chapter = lab.chapters[0]
        url, folder = f"/api/labs/{lab.id}/chapters/{chapter.id}", Path(get_settings().VOLUMES_DIR) / f"u{uid}" / lab.id
        assert api.post(f"{url}/focus", headers=h, json={}).json()["older_files"] is False
        name = chapter.folder or chapter.id
        containers._kept_path(folder).write_text(json.dumps({name: [f"{name}/hello.py"]}))
        (folder / name / "mine.txt").write_text("mine\n")
        assert api.post(f"{url}/focus", headers=h, json={}).json()["older_files"] is True
        assert api.post(f"{url}/focus", headers=h, json={"step": 1}).json()["older_files"] is True
        assert api.post(f"{url}/fresh", headers=h).json() == {"moved_to": f"before/{name}"}
        assert (folder / "before" / name / "mine.txt").read_text() == "mine\n" and not (folder / name / "mine.txt").exists()
        assert api.post(f"{url}/focus", headers=h, json={}).json()["older_files"] is False


# ---------- a chapter's folder gets another name ----------


def _renamed(tmp_path: Path) -> SimpleNamespace:
    """A lab whose second chapter lived in 01b-second until this release, and in 07-second long before."""
    starter = tmp_path / "labs" / "demo" / "starter"
    (starter / "02-second").mkdir(parents=True)
    (starter / "02-second" / "app.py").write_text("# TODO (task hello), today's version\n")
    (starter / "02-second" / "helper.py").write_text("X = 2\n")
    return SimpleNamespace(id="demo", starter_dir=starter, reveal="all", chapter_folders=dict,
                           chapters=[SimpleNamespace(id="first", folder="01-first", folder_was=[]),
                                     SimpleNamespace(id="second", folder="02-second", folder_was=["01b-second", "07-second"])])


def test_a_renamed_folder_takes_the_learners_work_along(tmp_path):
    lab = _renamed(tmp_path)
    _history(lab, {"02-second/app.py": ["# TODO: hello\n"], "02-second/helper.py": ["X = 1\n"]})
    ws = _learner(tmp_path, {"01b-second/app.py": "print('my own answer')\n", "01b-second/notes.txt": "mine\n", "01-first/a.txt": "a\n"})
    folder = Path(ws.volume_path)
    containers._write_record(folder, {"01-first/a.txt", "01b-second/app.py", "01b-second/helper.py"})  # helper.py was given, and deleted since
    assert containers.follow_renames(lab, ws) == ["01b-second"]
    containers.top_up(lab, ws)
    containers.refresh_untouched(lab, ws)
    assert sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()) == ["01-first/a.txt", "02-second/app.py", "02-second/notes.txt"]
    assert (folder / "02-second/app.py").read_text() == "print('my own answer')\n"
    assert containers._read_record(folder) == {"01-first/a.txt", "02-second/app.py", "02-second/helper.py"}
    assert containers.follow_renames(lab, ws) == []


def test_an_untouched_file_in_a_renamed_folder_becomes_todays(tmp_path):
    lab = _renamed(tmp_path)
    _history(lab, {"02-second/app.py": ["# TODO: hello\n"], "02-second/helper.py": ["X = 1\n"]})
    ws = _learner(tmp_path, {"07-second/app.py": "# TODO: hello\n", "07-second/helper.py": "X = 1\n"})
    containers._write_record(Path(ws.volume_path), {"07-second/app.py", "07-second/helper.py"})
    assert containers.follow_renames(lab, ws) == ["07-second"]
    assert containers.top_up(lab, ws) == []
    assert containers.refresh_untouched(lab, ws) == ["02-second/app.py", "02-second/helper.py"]
    assert (Path(ws.volume_path) / "02-second/helper.py").read_text() == "X = 2\n"


def test_a_page_left_open_during_the_release_saves_into_the_renamed_folder():
    """Python's chapter 13 lived in 12-functions-in-depth. The learner's page has a file of it open while the release goes live."""
    import random

    from fastapi.testclient import TestClient
    from sqlmodel import Session

    from app.db import engine
    from app.labs import get_lab
    from app.main import app
    from app.models import ChapterProgress

    with TestClient(app) as api:
        r = api.post("/api/auth/signup", json={"username": f"rename{random.randint(0, 10**8)}", "password": "secret123"}).json()
        h, uid, lab = {"Authorization": f"Bearer {r['token']}"}, r["user"]["id"], get_lab("python-basics")
        with Session(engine) as s:
            s.add(ChapterProgress(user_id=uid, lab_id=lab.id, chapter_id=lab.chapters[13].id))
            s.commit()
        url = f"/api/labs/{lab.id}/files"
        folder = Path(get_settings().VOLUMES_DIR) / f"u{uid}" / lab.id
        assert api.get(url, headers=h).status_code == 200
        (folder / "13-functions-in-depth").rename(folder / "12-functions-in-depth")  # as the last release gave it
        old = "12-functions-in-depth/functions.py"
        mine = {"path": old, "content": "# my own work\n"}
        assert api.put(f"{url}/content", headers=h, json=mine).status_code == 200
        seen = api.get(f"{url}/content", headers=h, params={"path": old}).json()
        assert (seen["path"], seen["content"]) == (old, "# my own work\n")
        assert api.put(f"{url}/content", headers=h, json={**mine, "content": "# more\n", "base": seen["version"]}).status_code == 200
        assert not (folder / "12-functions-in-depth").exists()
        assert (folder / "13-functions-in-depth" / "functions.py").read_text() == "# more\n"


def test_a_folder_of_the_learner_with_the_new_name_is_not_overwritten(tmp_path):
    lab = _renamed(tmp_path)
    ws = _learner(tmp_path, {"01b-second/app.py": "old\n", "02-second/own.py": "theirs\n"})
    folder = Path(ws.volume_path)
    assert containers.follow_renames(lab, ws) == []
    assert (folder / "01b-second/app.py").read_text() == "old\n" and (folder / "02-second/own.py").read_text() == "theirs\n"


def test_an_old_name_that_a_folder_has_today_is_refused():
    from app.labs import LabConfig, load_lab

    data = load_lab(get_settings().LABS_DIR / "python-basics").model_dump()
    for bad in ("02-functions", "a/b"):  # the folder of another chapter today, and a path
        chapters = [{**c, "folder_was": [bad] if i == 4 else []} for i, c in enumerate(data["chapters"])]
        with pytest.raises(ValueError, match="folder_was"):
            LabConfig.model_validate({**data, "chapters": chapters})


def test_the_history_follows_a_renamed_folder(tmp_path):
    sys.path.insert(0, str(TOOLS))
    try:
        import labbox_cli as cli
    finally:
        sys.path.remove(str(TOOLS))
    repo, env = tmp_path / "repo", {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
    lab = repo / "labs" / "demo"

    def commit(folder: str, text: str, yaml: str) -> str:
        (lab / "starter" / folder).mkdir(parents=True, exist_ok=True)
        (lab / "starter" / folder / "a.py").write_text(text)
        (lab / "lab.yaml").write_text(yaml)
        subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True)
        subprocess.run(["git", "commit", "-qm", "x"], cwd=repo, env=env, check=True)
        return containers.file_id(text.encode())

    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    one = commit("01b-second", "one\n", "chapters: [{id: second, folder: 01b-second}]\n")
    subprocess.run(["git", "mv", "labs/demo/starter/01b-second", "labs/demo/starter/02-second"], cwd=repo, env=env, check=True)
    commit("02-second", "two\n", "chapters: [{id: second, folder: 02-second, folder_was: [01b-second]}]\n")
    assert cli.starter_history(repo) == {"demo": {"02-second/a.py": [one]}}


# ---------- database files of an older Postgres ----------


def _db(image: str) -> SimpleNamespace:
    return SimpleNamespace(name="db", image=image, data="/var/lib/postgresql")


def test_old_postgres_files_are_set_aside(tmp_path):
    ws = SimpleNamespace(volume_path=str(tmp_path / "u1" / "sql"))
    folder = tmp_path / "u1" / "sql.services" / "db"
    assert services._other_version(ws, _db("postgres:19")) is None  # nothing there yet
    folder.mkdir(parents=True)
    assert services._other_version(ws, _db("postgres:19")) is None  # an empty folder is a new database
    (folder / "PG_VERSION").write_text("16\n")
    (folder / "base").mkdir()
    (folder / "base" / "1").write_bytes(b"x" * 2_000_000)
    assert services._other_version(ws, _db("postgres:16")) is None  # the version it was made with
    assert services._other_version(ws, SimpleNamespace(name="db", image="redis:8.12.2", data="/data")) is None
    assert services._other_version(ws, _db("postgres:19")) == "16"
    services._set_old_data_aside(ws, _db("postgres:19"), "16")
    aside = folder.with_name("db.pg16")
    assert not folder.exists() and (aside / "base" / "1").is_file()
    assert limits.service_data_mb(ws) < 0.1  # the learner's limit counts only the database in use

    # From version 18 on the files stand in <version>/docker.
    (folder / "19" / "docker").mkdir(parents=True)
    (folder / "19" / "docker" / "PG_VERSION").write_text("19\n")
    assert services._other_version(ws, _db("postgres:19")) is None
    assert services.old_data_folders(tmp_path / "u1" / "sql.services") == [aside]


def test_old_database_files_go_after_two_weeks(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "VOLUMES_DIR", tmp_path)
    for name, days in (("new", 1), ("old", 20)):
        folder = tmp_path / "u1" / f"{name}.services" / "db.pg16"
        folder.mkdir(parents=True)
        mark = folder / services.OLD_DATA_MARK
        mark.write_text("x")
        os.utime(mark, (time.time() - days * 86400,) * 2)
        (tmp_path / "u1" / f"{name}.services" / "db").mkdir()
    ok, summary = jobs.old_data_job()
    assert ok and summary.startswith("removed 1 ")
    assert (tmp_path / "u1" / "new.services" / "db.pg16").is_dir() and not (tmp_path / "u1" / "old.services" / "db.pg16").exists()
    assert (tmp_path / "u1" / "old.services" / "db").is_dir()  # the database in use stays


def test_a_changed_service_is_noticed():
    svc = SimpleNamespace(image="postgres:19", command=["postgres", "-c", "a=1"], data="/var/lib/postgresql")
    made = lambda **k: SimpleNamespace(attrs={"Config": {"Image": "postgres:19", "Cmd": ["postgres", "-c", "a=1"], **k.get("config", {})},
                                              "Mounts": [{"Destination": k.get("path", "/var/lib/postgresql")}]})
    assert not services._of_earlier_release(made(), svc)
    assert services._of_earlier_release(made(config={"Image": "postgres:16"}), svc)
    assert services._of_earlier_release(made(config={"Cmd": ["postgres", "-c", "a=2"]}), svc)
    assert services._of_earlier_release(made(path="/var/lib/postgresql/data"), svc)
