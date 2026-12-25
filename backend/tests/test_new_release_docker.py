"""A release with a new lab image or a newer database, seen from a learner who already has a machine (24 December): the
machine is rebuilt from the new image with the learner's own files, and a database of an older Postgres starts anew."""
import io
import random
import subprocess
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

from image_names import of_lab

pytestmark = pytest.mark.docker
docker = pytest.importorskip("docker")
OLD_POSTGRES = "postgres:16"
OLD_IMAGE = "labbox-test/old-release:1"


def _ready() -> bool:
    try:
        c = docker.from_env()
        c.ping()
        c.images.get(of_lab("python-basics"))
        return True
    except Exception:
        return False


if not _ready():
    pytest.skip("Docker or the python-basics image not available", allow_module_level=True)

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, select  # noqa: E402

from app import containers, lab_setup, services  # noqa: E402
from app.auth import create_token  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import engine, init_db  # noqa: E402
from app.labs import get_lab, init_labs, load_lab  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ChapterProgress, User  # noqa: E402


def sh(name: str, command: str, user: str = "1000") -> str:
    return subprocess.run(["docker", "exec", "-u", user, name, "sh", "-c", command], capture_output=True, text=True).stdout.strip()


@pytest.fixture
def learner() -> Iterator[tuple[Session, User]]:
    init_db()
    init_labs(get_settings().LABS_DIR)
    with Session(engine, expire_on_commit=False) as s:
        user = User(id=random.randint(10_000_000, 99_000_000), username=f"rel{random.randint(0, 10**9)}", password_hash="x", plan="pro")
        s.add(user)
        s.commit()
        yield s, user
        for lab_id in ("python-basics", "sql-from-zero"):
            lab = get_lab(lab_id)
            name = containers.container_name(user.id, lab_id)
            if (c := containers._get(name)) is not None:
                c.remove(force=True)
                services.remove_services(lab, containers.get_workspace(s, user, lab), wipe_data=True)


def test_a_machine_from_an_old_image_is_rebuilt_with_the_learners_files(learner):
    s, user = learner
    lab = get_lab("python-basics")
    client = docker.from_env()
    client.images.build(tag=OLD_IMAGE, rm=True, fileobj=io.BytesIO(
        f"FROM {lab.image}\nUSER root\nRUN echo old > /home/learner/.of-the-image && chown 1000 /home/learner/.of-the-image\nUSER learner\n".encode()))
    try:
        ws = containers.ensure_workspace(s, user, lab.model_copy(update={"image": OLD_IMAGE}))
        name = ws.container_name
        sh(name, "echo mine > ~/note.txt; ln ~/note.txt ~/same-note.txt; mkdir -p ~/deep/er; echo 2 > ~/deep/er/two; echo work > /workspace/work.txt")
        assert sh(name, "cat ~/.of-the-image") == "old"

        containers.ensure_workspace(s, user, lab, rebuild=False)  # Check, while the machine runs: judged as it is
        assert containers._get(name).attrs["Config"]["Image"] == OLD_IMAGE

        containers.ensure_workspace(s, user, lab)  # the lab is opened
        new = containers._get(name)
        assert new.attrs["Config"]["Image"] == lab.image and new.status == "running"
        assert sh(name, "cat ~/note.txt ~/same-note.txt ~/deep/er/two /workspace/work.txt").split() == ["mine", "mine", "2", "work"]
        assert sh(name, "touch ~/note.txt ~/deep/er/three && stat -c %u ~/note.txt ~/deep/er").split() == ["1000", "1000"]
        assert sh(name, "ls -a ~ | grep of-the-image") == ""  # what the old image brought stays with it

        containers.ensure_workspace(s, user, lab)  # once: the next visit keeps the machine
        assert containers._get(name).id == new.id
    finally:
        if (c := containers._get(containers.container_name(user.id, lab.id))) is not None and c.attrs["Config"]["Image"] == OLD_IMAGE:
            c.remove(force=True)
        client.images.remove(OLD_IMAGE, force=True)


def test_the_home_folder_survives_a_rebuild_that_fails_once(learner, monkeypatch):
    """The copy of the home folder waited in memory only: a full disk between the old machine and the new one lost it (25 December)."""
    s, user = learner
    lab = get_lab("python-basics")
    client = docker.from_env()
    client.images.build(tag=OLD_IMAGE, rm=True, fileobj=io.BytesIO(f"FROM {lab.image}\nLABEL old=1\n".encode()))
    real = containers._create
    try:
        ws = containers.ensure_workspace(s, user, lab.model_copy(update={"image": OLD_IMAGE}))
        name = ws.container_name
        sh(name, "echo mine > ~/note.txt; echo 'alias ll=ls' >> ~/.bashrc")

        def full_disk(*args):
            monkeypatch.setattr(containers, "_create", real)
            raise docker.errors.APIError("500 Server Error", explanation="no space left on device")

        monkeypatch.setattr(containers, "_create", full_disk)
        with pytest.raises(HTTPException, match="no space left"):
            containers.ensure_workspace(s, user, lab)
        assert containers._get(name) is None and containers._kept_home(ws).is_file()

        containers.ensure_workspace(s, user, lab)  # Try again
        assert sh(name, "cat ~/note.txt; tail -n 1 ~/.bashrc").split("\n") == ["mine", "alias ll=ls"]
        assert not containers._kept_home(ws).exists()
    finally:
        if (c := containers._get(containers.container_name(user.id, lab.id))) is not None and c.attrs["Config"]["Image"] == OLD_IMAGE:
            c.remove(force=True)
        client.images.remove(OLD_IMAGE, force=True)


def test_reset_deletes_what_a_container_wrote_as_root(learner):
    """`docker run -v ./data:/data` in the Docker course leaves files of root in /workspace, and Reset lab failed for good (25 December)."""
    s, user = learner
    lab = get_lab("python-basics")
    ws = containers.ensure_workspace(s, user, lab)
    docker.from_env().containers.run(lab.image, ["sh", "-c", "mkdir -p /w/data/deep && echo x > /w/data/deep/f && chmod 700 /w/data/deep"],
                                     user="0", remove=True, volumes={ws.volume_path: {"bind": "/w", "mode": "rw"}})
    (Path(ws.volume_path) / "mine").mkdir()
    (Path(ws.volume_path) / "mine" / "out").symlink_to(__file__)  # a link out of the folder: the link goes, not the file
    containers.reset_workspace(s, user, lab)
    assert not (Path(ws.volume_path) / "data").exists() and not (Path(ws.volume_path) / "mine").exists() and Path(__file__).is_file()
    assert (Path(ws.volume_path) / containers.visible_files(lab, 0)[0]).is_file() and containers.container_status(ws.container_name) == "running"


def test_a_page_that_stayed_open_keeps_its_machine(learner):
    """After a release every open page connects its terminal again by itself: that must not rebuild a machine somebody works on."""
    s, user = learner
    lab = get_lab("python-basics")
    client = docker.from_env()
    client.images.build(tag=OLD_IMAGE, rm=True, fileobj=io.BytesIO(f"FROM {lab.image}\nLABEL old=1\n".encode()))
    try:
        name = containers.ensure_workspace(s, user, lab.model_copy(update={"image": OLD_IMAGE})).container_name
        machine = containers._get(name).id
        sh(name, "echo at-work > /tmp/scratch")
        web = TestClient(app)
        with web.websocket_connect(f"/ws/terminal/{lab.id}?token={create_token(user)}") as terminal:
            assert terminal.receive_json()["message"] == "connected"
        assert containers._get(name).id == machine and sh(name, "cat /tmp/scratch") == "at-work"
    finally:
        if (c := containers._get(containers.container_name(user.id, lab.id))) is not None and c.attrs["Config"]["Image"] == OLD_IMAGE:
            c.remove(force=True)
        client.images.remove(OLD_IMAGE, force=True)


def test_a_database_of_an_older_postgres_starts_anew(learner, monkeypatch):
    try:
        docker.from_env().images.get(OLD_POSTGRES)
        docker.from_env().images.get(of_lab("sql-from-zero"))
    except docker.errors.ImageNotFound:
        pytest.skip(f"{OLD_POSTGRES} or the sql-from-zero image not available")
    s, user = learner
    lab = get_lab("sql-from-zero")
    first = lab.chapters[0].id
    old = lab.model_copy(update={"services": [lab.services[0].model_copy(update={"image": OLD_POSTGRES, "data": "/var/lib/postgresql/data"})]})
    lab_setup.run_setup(s, user, old, first)
    ws = containers.get_workspace(s, user, lab)
    name, folder = ws.container_name, Path(f"{ws.volume_path}.services")
    version = "psql -d postgres -tAc 'SHOW server_version'"
    done = select(ChapterProgress).where(ChapterProgress.user_id == user.id, ChapterProgress.chapter_id == first)
    assert sh(name, version).startswith("16")
    sh(name, "psql -d safar -c 'CREATE TABLE mine (id int)'")
    machine = containers._get(name).id

    containers.ensure_workspace(s, user, lab, first, rebuild=False)  # Check: the running database is judged as it is
    assert sh(name, version).startswith("16") and s.exec(done).one().setup_done

    # The new database is not ready in time at the first try. The next one must still know that the chapter's data is gone.
    monkeypatch.setattr(services, "READY_TIMEOUT_SECONDS", -1)
    monkeypatch.setattr(services, "READY_POLL_SECONDS", 0)
    try:
        containers.ensure_workspace(s, user, lab, first)
    except HTTPException as e:
        assert "did not become ready" in str(e.detail)
    monkeypatch.undo()
    containers.ensure_workspace(s, user, lab, first)
    assert sh(name, version).split(".")[0] == lab.services[0].image.split(":")[1].split(".")[0].split("-")[0]
    assert containers._get(name).id == machine  # the machine itself did not change
    s.expire_all()
    assert s.exec(done).one().setup_done is False
    assert [p.name for p in services.old_data_folders(folder)] == [f"{lab.services[0].name}.pg16"]

    lab_setup.run_setup(s, user, lab, first)  # the chapter is opened: its data is back, on the new version
    assert int(sh(name, "psql -d safar -tAc \"SELECT count(*) FROM pg_stat_user_tables\"")) >= 6
    machine_db = containers._get(services.service_container_name(ws, lab.services[0])).id
    containers.ensure_workspace(s, user, lab, first)
    assert containers._get(services.service_container_name(ws, lab.services[0])).id == machine_db  # once
    services.remove_services(lab, ws, wipe_data=True)  # Reset lab
    assert services.old_data_folders(folder) == []


def test_a_removed_database_takes_its_nameless_volume_with_it():
    """The image of Postgres asks for a volume. Docker keeps it when only the container is removed: two days of tests left 5,274 of them behind, and
    on a server they would slowly fill the disk (25 December)."""
    image = next(s.image for s in load_lab(Path(__file__).resolve().parents[2] / "labs" / "express-api").services if s.image.startswith("postgres:"))
    c = containers.client().containers.run(image, detach=True, environment={"POSTGRES_PASSWORD": "x"}, name=f"labtest-volume-{uuid.uuid4().hex[:6]}")
    try:
        c.reload()
        volume = next(m["Name"] for m in c.attrs["Mounts"] if m["Type"] == "volume")
        containers.client().volumes.get(volume)
        containers.remove_machine(c)
        with pytest.raises(docker.errors.NotFound):
            containers.client().volumes.get(volume)
    finally:
        try:
            c.remove(force=True, v=True)
        except docker.errors.NotFound:
            pass
