"""VS Code in the lab against real Docker: it starts in the learner's machine as the learner, answers
only through the signed-in /ide proxy (with our default settings on the start page), refuses requests
without its token, and a lab without a network gets a private one (still no internet) so the proxy
can reach it.

Needs: bash scripts/openvscode.sh and the lab images.
"""
import ipaddress
import json
import random
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from image_names import of_lab

pytestmark = pytest.mark.docker

docker = pytest.importorskip("docker")
IDE_DIR = Path("/srv/labbox/openvscode")


def _ready() -> bool:
    try:
        c = docker.from_env()
        c.images.get(of_lab("python-basics"))
        c.images.get(of_lab("fastapi-first-api"))
        c.images.get(of_lab("linux-on-call"))
        return (IDE_DIR / "current" / "bin" / "openvscode-server").exists()
    except Exception:
        return False


if not _ready():
    pytest.skip("Docker, the lab images or openvscode-server (scripts/openvscode.sh) are not available", allow_module_level=True)

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app import ide, services  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402


def sh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), capture_output=True, text=True)


def inspect(kind: str, name: str) -> dict:
    return json.loads(sh("docker", kind, "inspect", name).stdout)[0]


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    settings = get_settings()
    before = (settings.IDE_ENABLED, settings.IDE_DIR)
    settings.IDE_ENABLED, settings.IDE_DIR = True, IDE_DIR
    init_db()
    with Session(engine) as s:  # high ids: never clash with containers of a dev database
        s.add(User(id=random.randint(10_000_000, 99_000_000), username=f"seedi{random.randint(0, 10**9)}", password_hash="x"))
        s.commit()
    with TestClient(app) as c:
        yield c
    settings.IDE_ENABLED, settings.IDE_DIR = before
    for cid in sh("docker", "ps", "-aq", "--filter", "label=labbox=true", "--filter", "name=lab-u[0-9]{8}-").stdout.split():
        sh("docker", "rm", "-f", cid)
    for net in sh("docker", "network", "ls", "-q", "--filter", "label=labbox=true", "--filter", "name=labnet-u[0-9]{8}-").stdout.split():
        sh("docker", "network", "rm", net)


def signup(client: TestClient, name: str) -> tuple[dict, int]:
    r = client.post("/api/auth/signup", json={"username": f"{name}{random.randint(0, 10**6)}", "password": "secret123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]["id"]


def test_vscode_through_the_proxy(client: TestClient):
    h, uid = signup(client, "vs")
    r = client.post("/api/labs/fastapi-first-api/ide", headers=h)
    info = r.json()
    assert info["available"] and info["ready"], info
    assert info["url"].startswith("/ide/fastapi-first-api/?tkn=")
    # Each lab opens its own workspace file, so VS Code remembers open tabs per lab (one lab's tabs used
    # to reopen in the next, because every lab's folder is /workspace on the same address).
    assert info["url"].endswith("&workspace=/home/learner/.labbox/fastapi-first-api.code-workspace")

    # The token URL sets VS Code's own cookie, then the start page carries our defaults.
    page = client.get(info["url"], follow_redirects=True)
    assert page.status_code == 200 and "vscode-workbench-web-configuration" in page.text
    assert "security.workspace.trust.enabled" in page.text and "chat.disableAIFeatures" in page.text

    name = f"lab-u{uid}-fastapi-first-api"
    wsf = json.loads(sh("docker", "exec", name, "cat", ide.workspace_file("fastapi-first-api")).stdout)
    assert wsf["folders"] == [{"path": "/workspace"}]  # same files, paths and terminal as before
    # VS Code runs inside the machine as the learner; the machine keeps every lockdown.
    procs = sh("docker", "exec", name, "ps", "-o", "user:12,args", "-u", "1000").stdout
    assert "server-main.js" in procs
    assert "server-main.js" not in sh("docker", "exec", name, "ps", "-o", "args", "-u", "0").stdout
    host = inspect("container", name)["HostConfig"]
    assert host["CapDrop"] == ["ALL"] and not host["Privileged"] and host["SecurityOpt"] == ["no-new-privileges:true"]
    assert host["Memory"] == (512 + get_settings().IDE_EXTRA_MEMORY_MB) * 1024 * 1024  # room for VS Code
    mounts = {m["Destination"]: m for m in inspect("container", name)["Mounts"]}
    assert mounts[ide.MOUNT]["RW"] is False  # the VS Code files are read-only

    # Straight to the machine without the token: refused.
    ip = services.container_ip(name)
    assert httpx.get(f"http://{ip}:{ide.PORT}{ide.base_path('fastapi-first-api')}/", timeout=5).status_code == 403


def test_a_learner_only_ever_reaches_their_own_vscode(client: TestClient):
    h1, _ = signup(client, "own")
    assert client.post("/api/labs/fastapi-first-api/ide", headers=h1).json()["ready"]
    # A second learner who never started this lab: the proxy resolves to their (missing) machine.
    client.cookies.clear()
    h2, _ = signup(client, "other")
    client.post("/api/labs/fastapi-first-api/preview/ticket", headers=h2)  # their own proxy cookie
    client.cookies.set("labbox_preview", client.cookies.get("labbox_preview") or "", path="/ide")
    r = client.get("/ide/fastapi-first-api/")
    assert r.status_code == 503 and "not running" in r.text
    client.cookies.clear()
    gone = client.get("/ide/fastapi-first-api/")
    assert gone.status_code == 403  # and no cookie at all: refused
    # The refusal is a page that tells the lab page around it to open VS Code again (25 December): "Reload Window" ended on
    # a page about "your app on port 3333", or on an error in JSON.
    assert gone.headers["content-type"].startswith("text/html") and "kind: 'gone'" in gone.text and "3333" not in gone.text


def test_labs_without_network_get_a_private_one(client: TestClient):
    h, uid = signup(client, "net")
    assert client.post("/api/labs/linux-on-call/ide", headers=h).json()["ready"]
    net = f"labnet-u{uid}-linux-on-call"
    info = inspect("network", net)
    assert info["Internal"] is True  # still no internet
    # A small subnet from LabBox's own range, not a /16 from Docker's pool (which runs out at ~30 networks).
    subnet = ipaddress.ip_network(info["IPAM"]["Config"][0]["Subnet"])
    assert subnet.prefixlen == 28 and subnet.subnet_of(ipaddress.ip_network(get_settings().LAB_SUBNET_POOL))
    assert list(inspect("container", f"lab-u{uid}-linux-on-call")["NetworkSettings"]["Networks"]) == [net]


def test_machines_from_before_vscode_are_upgraded_and_keep_the_home_folder(client: TestClient):
    settings = get_settings()
    h, uid = signup(client, "old")
    name = f"lab-u{uid}-linux-on-call"
    settings.IDE_ENABLED = False  # a machine made before VS Code was set up
    try:
        assert client.post("/api/labs/linux-on-call/workspace/start", headers=h).status_code == 200
    finally:
        settings.IDE_ENABLED = True
    assert ide.MOUNT not in {m["Destination"] for m in inspect("container", name)["Mounts"]}
    sh("docker", "exec", "-u", "1000", name, "sh", "-c", "echo remembered > ~/.notes")

    info = client.post("/api/labs/linux-on-call/ide", headers=h).json()
    assert info["ready"], info
    assert ide.MOUNT in {m["Destination"] for m in inspect("container", name)["Mounts"]}
    assert sh("docker", "exec", "-u", "1000", name, "cat", "/home/learner/.notes").stdout.strip() == "remembered"
    assert sh("docker", "exec", "-u", "1000", name, "stat", "-c", "%u", "/home/learner/.notes").stdout.strip() == "1000"


def test_language_labs_have_no_vscode_and_old_machines_lose_it(client: TestClient):
    """Owner, 2 December: no VS Code in the language labs (`ide: false`). The machine gets no VS Code files and no
    extra memory, /ide answers "not here", and a machine built with VS Code before is rebuilt once without it,
    keeping the learner's home folder."""
    from app.labs import get_lab

    h, uid = signup(client, "lang")
    name = f"lab-u{uid}-python-basics"
    lab = get_lab("python-basics")
    assert lab.ide is False
    lab.ide = True  # a machine made while the lab still had VS Code
    try:
        assert client.post("/api/labs/python-basics/workspace/start", headers=h).status_code == 200
    finally:
        lab.ide = False
    assert ide.MOUNT in {m["Destination"] for m in inspect("container", name)["Mounts"]}
    sh("docker", "exec", "-u", "1000", name, "sh", "-c", "echo kept > ~/.notes")

    assert client.post("/api/labs/python-basics/workspace/start", headers=h).status_code == 200
    box = inspect("container", name)
    assert ide.MOUNT not in {m["Destination"] for m in box["Mounts"]}
    assert box["HostConfig"]["Memory"] == 512 * 1024 * 1024  # no extra room for VS Code
    assert sh("docker", "exec", "-u", "1000", name, "cat", "/home/learner/.notes").stdout.strip() == "kept"

    assert client.post("/api/labs/python-basics/ide", headers=h).json() == {"available": False, "ready": False, "url": "", "login": "", "started": False}
    assert client.get("/ide/python-basics/").status_code == 404
    assert client.get("/api/labs/python-basics", headers=h).json()["ide"] is False
    assert client.get("/api/labs/fastapi-first-api", headers=h).json()["ide"] is True
