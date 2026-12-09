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



def _kube_ready() -> bool:
    try:
        import docker

        return _sysbox_ready() and bool(docker.from_env().images.get("labbox/kube:v1"))
    except Exception:
        return False


@pytest.fixture(scope="module")
def kube_machine() -> Iterator[str]:
    init_db()
    uid = random.randint(10_000_000, 99_000_000)
    lab = sysbox_lab(["docker"])
    lab = lab.model_copy(update={"image": "labbox/kube:v1",
                                 "resources": lab.resources.model_copy(update={"memory": "2g", "pids_limit": 2048})})
    with Session(engine) as s:
        user = User(id=uid, username=f"kube{random.randint(0, 10**9)}", password_hash="x")
        s.add(user)
        s.commit()
        name = containers.ensure_workspace(s, user, lab).container_name
    try:
        yield name
    finally:
        with Session(engine) as s:
            services.remove_services(lab, containers.get_workspace(s, s.get(User, uid), lab), wipe_data=True)
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


@pytest.mark.docker
@pytest.mark.skipif(not _kube_ready(), reason="Sysbox or labbox/kube not available")
def test_kubernetes_runs_the_learners_own_image(kube_machine: str):
    """k3s on the machine's own Docker, on the private lab network with Docker Hub as the only way out: the node gets
    Ready, and an image the learner builds runs in a pod without a registry."""
    # A login shell (the learner's terminal) waits until the machine says it is ready, then kubectl just works.
    out = subprocess.run(["docker", "exec", "-u", "1000", kube_machine, "bash", "-lc", "kubectl get node lab --no-headers"],
                         capture_output=True, text=True, timeout=150)
    assert " Ready " in out.stdout, out.stdout + out.stderr
    assert "ready." in out.stdout or "Starting" not in out.stdout
    out = sh(kube_machine, "cd /tmp && printf 'FROM busybox:1.37\\nCMD [\"sh\",\"-c\",\"echo hi from my image; sleep 600\"]\\n'"
                           " > Dockerfile && docker build -q -t hello:1 . >/dev/null && kubectl run hello --image=hello:1"
                           " --image-pull-policy=Never >/dev/null && kubectl wait --for=condition=Ready pod/hello"
                           " --timeout=120s >/dev/null && sleep 1 && kubectl logs hello", timeout=240)
    assert "hi from my image" in out.stdout, out.stdout + out.stderr
    out = sh(kube_machine, "kubectl -n kube-system wait --for=condition=Ready pod -l k8s-app=kube-dns --timeout=120s", timeout=150)
    assert out.returncode == 0, out.stdout + out.stderr  # cluster DNS came up (its image pulled through the proxy)


@pytest.mark.docker
@needs_sysbox
def test_pulls_go_through_the_shared_docker_hub_cache(machine: str):
    """One cache for every Sysbox machine: Docker Hub counts anonymous pulls per address, and the server has one."""
    import docker

    sh(machine, "docker pull -q busybox:1.37", timeout=180)
    cache = docker.from_env().containers.get(services.mirror_name())
    hc = cache.attrs["HostConfig"]
    assert hc["CapDrop"] == ["ALL"] and hc["ReadonlyRootfs"] is True and hc["Memory"] == 256 * 1024 * 1024
    nets = cache.attrs["NetworkSettings"]["Networks"]
    lab_net = next(n for n in nets if n.startswith("labnet-"))
    assert "mirror" in (nets[lab_net].get("Aliases") or [])
    out = sh(machine, "curl -s http://mirror:5000/v2/_catalog")
    assert "library/busybox" in out.stdout, out.stdout + out.stderr  # the image came through the cache


@pytest.mark.docker
@needs_sysbox
def test_the_network_job_detaches_the_cache():
    import docker


    client = docker.from_env()
    cache = services._ensure_mirror()
    net = client.networks.create(f"labnet-u{random.randint(10_000_000, 99_000_000)}-gone", labels={"labbox": "true"})
    try:
        net.connect(cache, aliases=["mirror"])
        services.detach_mirror(net)
        net.reload()
        assert not net.attrs.get("Containers")
    finally:
        net.remove()
