"""Item 5 (5 December): lab machines have no open internet. A lab with workspace.packages reaches its package registry
through its own small proxy and nothing else; a machine built on Docker's network before is rebuilt once."""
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
        c.images.get(of_lab("python-basics"))
        c.images.get(base("egress"))
        return True
    except Exception:
        return False


if not _ready():
    pytest.skip("Docker, the python-basics image or labbox/egress not available", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app import containers, services  # noqa: E402
from app.db import engine, init_db  # noqa: E402
from app.labs import get_lab  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402

LAB = "python-basics"
FETCH = """
import sys, urllib.request
try:
    print(urllib.request.urlopen(sys.argv[1], timeout=20).status)
except Exception as e:
    print("BLOCKED", type(e).__name__, str(e)[:80])
"""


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
    r = client.post("/api/auth/signup", json={"username": f"egress{random.randint(0, 10**6)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]


def fetch(name: str, url: str) -> str:
    return docker_cli("exec", "-u", "1000", name, "python3", "-c", FETCH, url)


def test_the_machine_reaches_pypi_and_nothing_else(client, learner):
    h, uid = learner
    assert client.post(f"/api/labs/{LAB}/workspace/start", headers=h).status_code == 200
    name = containers.container_name(uid, LAB)
    assert docker_cli("inspect", "-f", "{{.HostConfig.NetworkMode}}", name) != "bridge"  # only its private network
    assert fetch(name, "https://pypi.org/simple/requests/") == "200"
    assert fetch(name, "https://example.com/").startswith("BLOCKED")
    assert fetch(name, "https://registry.npmjs.org/").startswith("BLOCKED")  # another language's registry too
    # Around the proxy there is no way out at all (not even names).
    out = docker_cli("exec", "-u", "1000", "-e", "HTTPS_PROXY=", "-e", "https_proxy=", name, "python3", "-c", FETCH,
                     "https://example.com/")
    assert out.startswith("BLOCKED")
    # An address inside the machine (a container's, a pod's) is asked directly: the proxy's "403 Filtered" helped nobody.
    assert docker_cli("exec", "-u", "1000", name, "sh", "-c", "curl -s -m 2 -o /dev/null -w '%{http_code}' http://10.250.0.2/; true") == "000"
    # pip works as the chapter 16 lesson says.
    out = subprocess.run(["docker", "exec", "-u", "1000", name, "sh", "-c",
                          "cd /tmp && pip download -q --no-deps requests -d /tmp/dl && ls /tmp/dl"],
                         capture_output=True, text=True, timeout=120).stdout
    assert "requests-" in out


def test_the_proxy_is_locked_down(client, learner):
    _, uid = learner
    ws_name = containers.container_name(uid, LAB)
    proxy = f"{ws_name}-packages"
    c = docker.from_env().containers.get(proxy)
    hc = c.attrs["HostConfig"]
    assert hc["ReadonlyRootfs"] is True and hc["CapDrop"] == ["ALL"] and hc["Memory"] == 32 * 1024 * 1024
    assert c.attrs["Config"]["User"] == "65534:65534"
    assert c.attrs["Config"]["Labels"]["labbox.kind"] == "egress"


def test_a_machine_built_on_dockers_network_is_rebuilt_on_its_private_one(client):
    r = client.post("/api/auth/signup", json={"username": f"oldnet{random.randint(0, 10**6)}", "password": "secret123"})
    client.cookies.clear()
    h, uid = {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]
    lab = get_lab(LAB)
    old = lab.model_copy(update={"workspace": lab.workspace.model_copy(update={"network": "bridge", "packages": []})})
    with Session(engine) as s:
        user = s.get(User, uid)
        ws = containers.get_workspace(s, user, lab)
        containers._create(old, ws)  # the machine as it was built before 5 December
        name = ws.container_name
    assert docker_cli("inspect", "-f", "{{.HostConfig.NetworkMode}}", name) == "bridge"
    subprocess.run(["docker", "exec", "-u", "1000", name, "sh", "-c", "echo kept > ~/note.txt"], check=True)
    assert client.post(f"/api/labs/{LAB}/workspace/start", headers=h).status_code == 200
    assert docker_cli("inspect", "-f", "{{.HostConfig.NetworkMode}}", name) != "bridge"
    assert docker_cli("exec", "-u", "1000", name, "cat", "/home/learner/note.txt") == "kept"  # the home folder came along
    assert fetch(name, "https://pypi.org/simple/requests/") == "200"
    assert fetch(name, "https://example.com/").startswith("BLOCKED")


def test_reset_removes_the_proxy(client, learner):
    _, uid = learner
    lab = get_lab(LAB)
    with Session(engine) as s:
        ws = containers.get_workspace(s, s.get(User, uid), lab)
        services.remove_services(lab, ws, wipe_data=False)
    assert docker_cli("ps", "-aq", "--filter", f"name={ws.container_name}-packages") == ""


def test_long_output_never_opens_a_pager():
    """psql and git send long output to `less`, which waits at ":" in the small terminal panel. Machines say PAGER=cat; a lab
    that teaches the pager says otherwise in its workspace.env."""
    lab = get_lab(LAB)
    plain = containers.machine_env(lab, None)
    taught = containers.machine_env(lab.model_copy(update={"workspace": lab.workspace.model_copy(update={"env": {"PAGER": "less"}})}), None)
    assert plain["PAGER"] == "cat" and taught["PAGER"] == "less"
