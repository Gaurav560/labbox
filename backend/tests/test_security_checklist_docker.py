"""The POC spec's security checklist (labbox-poc-spec.md section 13), checked on real containers (owner, 8 December:
"walk the security checklist line by line"). Every container a learner causes (their machine, its database, the
gateway relay, the package proxy, a check) is inspected as Docker actually made it."""
import random
import subprocess
from collections.abc import Iterator

import pytest

from image_names import base, of_lab

pytestmark = pytest.mark.docker
docker = pytest.importorskip("docker")


def _ready() -> bool:
    try:
        c = docker.from_env()
        c.ping()
        for image in (of_lab("python-basics"), of_lab("sql-from-zero"), of_lab("agent-from-scratch"), base("egress")):
            c.images.get(image)
        return True
    except Exception:
        return False


if not _ready():
    pytest.skip("Docker or the lab images are not available", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app import containers  # noqa: E402
from app.db import engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402

LABS = ["python-basics", "sql-from-zero", "agent-from-scratch"]  # package proxy, a database service, the AI relay


def docker_cli(*args: str) -> str:
    return subprocess.run(["docker", *args], capture_output=True, text=True).stdout.strip()


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    init_db()
    with Session(engine) as s:
        s.add(User(id=random.randint(10_000_000, 99_000_000), username=f"seed{random.randint(0, 10**9)}", password_hash="x"))
        s.commit()
    with TestClient(app) as c:
        yield c
    for cid in docker_cli("ps", "-aq", "--filter", "label=labbox=true", "--filter", "name=lab-u[0-9]{8}-").split():
        subprocess.run(["docker", "rm", "-f", cid], capture_output=True)


@pytest.fixture(scope="module")
def learner(client: TestClient) -> tuple[dict, int]:
    r = client.post("/api/auth/signup", json={"username": f"sec{random.randint(0, 10**6)}x", "password": "secret123"})
    client.cookies.clear()
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    for lab in LABS:
        assert client.post(f"/api/labs/{lab}/workspace/start", headers=h).status_code == 200, lab
    return h, r.json()["user"]["id"]


def theirs(uid: int) -> list:
    return docker.from_env().containers.list(all=True, filters={"label": f"labbox.user={uid}"})


def test_every_container_is_locked_down(learner):
    """cap_drop ALL, no-new-privileges, pids, memory and CPU limits, never privileged, never the Docker socket."""
    _, uid = learner
    found = theirs(uid)
    kinds = {c.labels.get("labbox.kind") for c in found}
    assert {"workspace", "service", "relay", "egress"} <= kinds, kinds
    for c in found:
        hc = c.attrs["HostConfig"]
        name = c.name
        assert hc.get("CapDrop") == ["ALL"], name
        assert any(o.startswith("no-new-privileges") for o in hc.get("SecurityOpt") or []), name
        assert (hc.get("PidsLimit") or 0) > 0, name
        assert (hc.get("Memory") or 0) > 0, name
        assert (hc.get("NanoCpus") or 0) > 0, name
        assert hc.get("Privileged") is False, name
        mounts = [m.get("Source", "") for m in c.attrs.get("Mounts", [])]
        assert not any("docker.sock" in m for m in mounts), name


def running(client: TestClient, h: dict, uid: int, lab: str):
    """Start (or wake) one lab machine; a learner keeps at most two running, so earlier ones may have stopped."""
    assert client.post(f"/api/labs/{lab}/workspace/start", headers=h).status_code == 200
    return docker.from_env().containers.get(containers.container_name(uid, lab))


def test_learner_machines_run_as_uid_1000(client, learner):
    h, uid = learner
    for c in theirs(uid):
        if c.labels.get("labbox.kind") == "workspace":
            assert c.attrs["Config"]["User"] == "1000:1000", c.name
    c = running(client, h, uid, "python-basics")
    assert docker_cli("exec", c.name, "id", "-u") == "1000"


def test_no_lab_machine_reaches_the_cloud_metadata_service(client, learner):
    """169.254.169.254 holds a cloud server's credentials. Lab machines are on internal networks (and the package proxy
    refuses anything but its registries), so learner code has no route to it."""
    h, uid = learner
    for lab in LABS:
        c = running(client, h, uid, lab)
        out = subprocess.run(["docker", "exec", c.name, "sh", "-c",
                              "env -u HTTP_PROXY -u http_proxy timeout 5 bash -c 'exec 3<>/dev/tcp/169.254.169.254/80' "
                              "&& echo REACHED || echo BLOCKED"], capture_output=True, text=True).stdout
        assert "BLOCKED" in out and "REACHED" not in out, c.name
        if c.labels.get("labbox.lab") == "python-basics":  # and the proxy will not fetch it either
            via = subprocess.run(["docker", "exec", c.name, "sh", "-c",
                                  "python3 -c \"import urllib.request; urllib.request.urlopen('http://169.254.169.254/latest/meta-data/', timeout=5)\" "
                                  "2>&1 | tail -1"], capture_output=True, text=True).stdout
            assert "403" in via or "Filtered" in via or "refused" in via.lower() or "Errno" in via, via


def test_hidden_tests_never_reach_the_workspace(learner):
    _, uid = learner
    with Session(engine) as s:
        for lab_id in LABS:
            from app.labs import get_lab

            lab = get_lab(lab_id)
            ws = containers.get_workspace(s, s.get(User, uid), lab)
            hidden = {p.name for p in lab.tests_dir.rglob("*") if p.is_file()} - {p.name for p in lab.starter_dir.rglob("*") if p.is_file()}
            present = {p.name for p in __import__("pathlib").Path(ws.volume_path).rglob("*") if p.is_file()}
            assert not (hidden & present), (lab_id, hidden & present)


def test_a_check_runs_without_network_and_reads_tests_read_only(client, learner, monkeypatch):
    """Recorded as Docker is asked to start the check container, during a real Check."""
    h, _ = learner
    from app import checker

    from docker.models.containers import ContainerCollection

    seen = {}
    real = ContainerCollection.run

    def spy(self, *args, **kwargs):
        if str(kwargs.get("name", "")).startswith("check-"):
            seen.update(kwargs)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(ContainerCollection, "run", spy)
    r = client.post("/api/labs/python-basics/check", headers=h, json={"chapter_id": "01-functions"})
    assert r.status_code == 200, r.text
    assert seen, "no check container was started"
    assert seen["network_mode"] == "none"
    assert seen["cap_drop"] == ["ALL"] and seen["security_opt"] == ["no-new-privileges:true"]
    assert seen["user"] == containers.LEARNER_USER
    tests = [v for v in seen["volumes"].values() if v["bind"] == "/check/tests"]
    assert tests and tests[0]["mode"] == "ro"
    assert checker.CHECK_PIDS_LIMIT and seen["pids_limit"] > 0


def test_websockets_need_a_login(client):
    from starlette.websockets import WebSocketDisconnect

    with client.websocket_connect("/ws/terminal/python-basics?ticket=nope") as ws:
        assert ws.receive_json()["type"] == "error"
    for path in ("/preview/python-basics/8000/x", "/ide/python-basics/x"):
        with pytest.raises(WebSocketDisconnect) as closed:
            with client.websocket_connect(path):
                pass
        assert closed.value.code in (4403, 4404), path
