"""Memory savings per lab (owner, 2 December): a lab's database starts only at the chapter that first uses it
(from_chapter), every machine and service has a soft memory limit at half its ceiling, and idle machines stop after
10 minutes instead of 15."""
import json
import random
import subprocess
from collections.abc import Iterator

import pytest

from app import containers
from app.config import Settings, get_settings
from app.labs import LabConfig, load_lab


def get_lab(lab_id: str) -> LabConfig:
    return load_lab(get_settings().LABS_DIR / lab_id)

EXPRESS = "express-api"


def test_sizes_and_soft_limits():
    assert containers.megabytes("512m") == 512 and containers.megabytes("2g") == 2048 and containers.megabytes("1.5g") == 1536
    assert containers.soft_limit("1g") == "512m" and containers.soft_limit("64m") == "32m" and containers.soft_limit("20m") == "16m"
    assert containers.security_options(get_lab("python-basics"))["mem_reservation"] == "256m"
    assert Settings.model_fields["IDLE_STOP_MINUTES"].default == 10


def test_a_service_can_wait_for_its_chapter():
    lab = get_lab(EXPRESS)
    assert lab.gated_services and [s.from_chapter for s in lab.services] == ["postgres"]
    at = lab.chapter_index("postgres")
    assert at == 10  # chapter 11, the first that uses Postgres
    assert lab.services_upto(0) == [] and lab.services_upto(at - 1) == []
    assert [s.name for s in lab.services_upto(at)] == ["db"] and [s.name for s in lab.services_upto(None)] == ["db"]
    assert not get_lab("sql-from-zero").gated_services  # other labs start their services with the machine, as before
    data = lab.model_dump()
    data["services"][0]["from_chapter"] = "no-such-chapter"
    with pytest.raises(ValueError, match="from_chapter"):
        LabConfig.model_validate(data)


# ---------- with Docker ----------


def _ready() -> bool:
    try:
        import docker

        c = docker.from_env()
        c.images.get("labbox/express-api:v2")
        c.images.get("postgres:19")
        return True
    except Exception:
        return False


def sh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), capture_output=True, text=True)


def inspect(name: str) -> dict | None:
    r = sh("docker", "inspect", name)
    return json.loads(r.stdout)[0] if r.returncode == 0 else None


@pytest.fixture(scope="module")
def client() -> Iterator:
    if not _ready():
        pytest.skip("Docker or the Express images are not available")
    from fastapi.testclient import TestClient
    from sqlmodel import Session

    from app.db import engine, init_db
    from app.main import app
    from app.models import User

    init_db()
    with Session(engine) as s:  # high ids: never clash with containers of a dev database
        s.add(User(id=random.randint(10_000_000, 99_000_000), username=f"seedm{random.randint(0, 10**9)}", password_hash="x"))
        s.commit()
    with TestClient(app) as c:
        yield c
    for cid in sh("docker", "ps", "-aq", "--filter", "label=labbox=true", "--filter", f"name=lab-u[0-9]{{8}}-{EXPRESS}").stdout.split():
        sh("docker", "rm", "-f", cid)
    for net in sh("docker", "network", "ls", "-q", "--filter", "label=labbox=true", "--filter", f"name=labnet-u[0-9]{{8}}-{EXPRESS}").stdout.split():
        sh("docker", "network", "rm", net)


@pytest.mark.docker
def test_express_starts_its_database_at_chapter_11(client):
    r = client.post("/api/auth/signup", json={"username": f"mem{random.randint(0, 10**8)}", "password": "secret123"})
    h, uid = {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]
    machine, db = f"lab-u{uid}-{EXPRESS}", f"lab-u{uid}-{EXPRESS}-db"
    assert client.post(f"/api/labs/{EXPRESS}/workspace/start", headers=h).status_code == 200
    box = inspect(machine)
    assert box["State"]["Running"]
    assert box["HostConfig"]["MemoryReservation"] == 512 * 1024 * 1024  # half of its 1 GB ceiling
    assert inspect(db) is None  # chapter 1: no Postgres yet
    assert client.get(f"/api/labs/{EXPRESS}/workspace/status", headers=h).json()["services"] == []
    # Chapter 10 still needs none; opening chapter 11 starts it, ready, with a soft limit at half its ceiling.
    assert client.post(f"/api/labs/{EXPRESS}/chapters/rest-design/focus", headers=h, json={}).status_code == 200
    assert inspect(db) is None
    # What the lab page does when a chapter opens: record it (GET progress), then focus its file.
    assert client.get(f"/api/labs/{EXPRESS}/chapters/postgres/progress", headers=h).status_code == 200
    assert client.post(f"/api/labs/{EXPRESS}/chapters/postgres/focus", headers=h, json={}).status_code == 200
    pg = inspect(db)
    assert pg is not None and pg["State"]["Running"]
    assert pg["HostConfig"]["MemoryReservation"] == 256 * 1024 * 1024
    assert sh("docker", "exec", db, "pg_isready", "-h", "127.0.0.1", "-U", "postgres").returncode == 0
    assert client.get(f"/api/labs/{EXPRESS}/workspace/status", headers=h).json()["services"] == [{"name": "db", "status": "running"}]
    # Stopping and starting the machine brings it back with the machine (they reached chapter 11).
    client.post(f"/api/labs/{EXPRESS}/workspace/stop", headers=h)
    assert not inspect(db)["State"]["Running"]
    assert client.post(f"/api/labs/{EXPRESS}/workspace/start", headers=h).status_code == 200
    assert inspect(db)["State"]["Running"]
