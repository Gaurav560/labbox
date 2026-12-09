"""Phase F (9 December): a lab with `runtime: sysbox` gets a machine with its own Docker Engine. Root inside is an
unprivileged user on the host (Sysbox user namespaces); the learner drives Docker through the docker group; docker
pull reaches Docker Hub through the machine's package proxy and nothing else."""
import random
import subprocess
from collections.abc import Iterator

import pytest
from sqlmodel import Session

from app import containers, services
from app.db import engine, init_db
from app.config import get_settings
from app.labs import load_lab
from app.models import User

LAB = "python-basics"


def get_lab(lab_id: str):
    return load_lab(get_settings().LABS_DIR / lab_id)


def sysbox_lab(packages: list[str] | None = None):
    lab = get_lab(LAB)
    ws = lab.workspace.model_copy(update={"network": "lab", "packages": packages or []})
    return lab.model_copy(update={"runtime": "sysbox", "image": "labbox/docker:v1", "workspace": ws, "ide": False})


def test_sysbox_machine_options():
    opts = containers.security_options(sysbox_lab())
    assert opts["runtime"] == "sysbox-runc"
    assert opts["user"] == "root"  # root inside the machine's own user namespace, to start dockerd
    assert "cap_drop" not in opts
    assert opts["security_opt"] == ["no-new-privileges:true"]
    plain = containers.security_options(get_lab(LAB))
    assert plain["cap_drop"] == ["ALL"] and plain["user"] == containers.LEARNER_USER  # other labs unchanged


def _sysbox_ready() -> bool:
    try:
        import docker

        c = docker.from_env()
        return "sysbox-runc" in c.info().get("Runtimes", {}) and bool(c.images.get("labbox/docker:v1")) \
            and bool(c.images.get("labbox/egress:v1"))
    except Exception:
        return False


needs_sysbox = pytest.mark.skipif(not _sysbox_ready(), reason="Sysbox, labbox/docker or labbox/egress not available")


def sh(name: str, script: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "exec", "-u", "1000", name, "sh", "-c", script],
                          capture_output=True, text=True, timeout=timeout)


@pytest.fixture(scope="module")
def machine() -> Iterator[str]:
    init_db()
    uid = random.randint(10_000_000, 99_000_000)
    lab = sysbox_lab(["docker"])
    with Session(engine) as s:
        user = User(id=uid, username=f"sysbox{random.randint(0, 10**9)}", password_hash="x")
        s.add(user)
        s.commit()
        ws = containers.ensure_workspace(s, user, lab)
        name = ws.container_name
    try:
        yield name
    finally:
        with Session(engine) as s:
            ws = containers.get_workspace(s, s.get(User, uid), lab)
            services.remove_services(lab, ws, wipe_data=True)
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


@pytest.mark.docker
@needs_sysbox
def test_the_learner_builds_images(machine: str):
    out = sh(machine, "id -un; id -Gn; docker info --format '{{.ServerVersion}}'")
    assert out.returncode == 0, out.stderr
    user, groups, version = out.stdout.split("\n")[:3]
    assert user == "learner" and "docker" in groups.split() and version
    out = sh(machine, "mkdir -p /tmp/s && cd /tmp/s && printf 'FROM scratch\\nCOPY hi.txt /\\n' > Dockerfile "
                      "&& echo hello > hi.txt && docker build -q -t mine . >/dev/null && docker images --format '{{.Repository}}'")
    assert "mine" in out.stdout.split(), out.stderr


@pytest.mark.docker
@needs_sysbox
def test_root_inside_is_nobody_on_the_host(machine: str):
    hc = subprocess.run(["docker", "inspect", "-f", "{{.HostConfig.Runtime}} {{.HostConfig.Privileged}}", machine],
                        capture_output=True, text=True).stdout.split()
    assert hc == ["sysbox-runc", "false"]
    uid_map = subprocess.run(["docker", "exec", machine, "cat", "/proc/self/uid_map"], capture_output=True, text=True).stdout.split()
    assert uid_map[0] == "0" and int(uid_map[1]) >= 100_000  # root inside maps to a high, unprivileged host uid


@pytest.mark.docker
@needs_sysbox
def test_docker_pull_reaches_docker_hub_and_nothing_else(machine: str):
    out = sh(machine, "docker pull -q hello-world && docker run --rm hello-world | head -2", timeout=180)
    assert "Hello from Docker!" in out.stdout, out.stdout + out.stderr
    out = sh(machine, "curl -sS -m 15 -o /dev/null -w '%{http_code}' https://example.com/ || true")
    assert "200" not in out.stdout
    out = sh(machine, "HTTPS_PROXY= https_proxy= curl -sS -m 10 -o /dev/null https://example.com/ && echo OPEN || echo BLOCKED")
    assert out.stdout.strip().endswith("BLOCKED")

