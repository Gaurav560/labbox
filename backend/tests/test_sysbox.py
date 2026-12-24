"""Phase F (9 December): a lab with `runtime: sysbox` gets a machine with its own Docker Engine. Root inside is an
unprivileged user on the host (Sysbox user namespaces); the learner drives Docker through the docker group; docker
pull reaches Docker Hub through the machine's package proxy and nothing else."""
import random
import subprocess
from collections.abc import Iterator

import pytest
from image_names import base
from sqlmodel import Session

from app import containers, services
from app.db import engine, init_db
from app.config import get_settings
from app.labs import load_lab
from app.models import User


def machine_fixture_state():
    from tests.test_sysbox import machine as fixture  # noqa: F401
    return _STATE["lab"], _STATE["ws"]


_STATE: dict = {}

LAB = "python-basics"


def get_lab(lab_id: str):
    return load_lab(get_settings().LABS_DIR / lab_id)


def sysbox_lab(packages: list[str] | None = None, root=None):
    lab = get_lab(LAB)
    ws = lab.workspace.model_copy(update={"network": "lab", "packages": packages or []})
    update = {"runtime": "sysbox", "image": base("docker"), "workspace": ws, "ide": False}
    if root is not None:  # a machine-mode lab whose tests are in `root`/tests
        update |= {"root": root, "check": lab.check.model_copy(update={"mode": "machine", "command": ["sh", "/check/tests/run.sh"],
                                                                         "timeout_seconds": 60})}
    return lab.model_copy(update=update)


def test_sysbox_machine_options():
    opts = containers.security_options(sysbox_lab())
    assert opts["runtime"] == "sysbox-runc"
    assert opts["user"] == "root"  # root inside the machine's own user namespace, to start dockerd
    assert "cap_drop" not in opts
    assert opts["security_opt"] == ["no-new-privileges:true"]
    # Terminals and VS Code run as the plain uid there, so the learner keeps their docker group ("uid:gid" drops it).
    assert containers.exec_user(sysbox_lab()) == "1000" and containers.exec_user(get_lab(LAB)) == containers.LEARNER_USER
    plain = containers.security_options(get_lab(LAB))
    assert plain["cap_drop"] == ["ALL"] and plain["user"] == containers.LEARNER_USER  # other labs unchanged


def _sysbox_ready() -> bool:
    try:
        import docker

        c = docker.from_env()
        return "sysbox-runc" in c.info().get("Runtimes", {}) and bool(c.images.get(base("docker"))) \
            and bool(c.images.get(base("egress")))
    except Exception:
        return False


needs_sysbox = pytest.mark.skipif(not _sysbox_ready(), reason="Sysbox, labbox/docker or labbox/egress not available")


def sh(name: str, script: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "exec", "-u", "1000", name, "sh", "-c", script],
                          capture_output=True, text=True, timeout=timeout)


CHECK = r"""
# a machine-mode check: runs as root in the learner's machine, with their own Docker
task=$(echo "$LABBOX_TASKS" | cut -d, -f1)
where="$(pwd) $(id -un) $(stat -c %a /check)"
if [ "$(docker inspect -f '{{.State.Running}}' hello-box 2>/dev/null)" = true ]; then
  echo "@@RESULT {\"task\": \"$task\", \"passed\": true, \"message\": \"hello-box runs ($where)\"}"
else
  echo "@@RESULT {\"task\": \"$task\", \"passed\": false, \"message\": \"No running container named hello-box ($where)\"}"
fi
"""


@pytest.fixture(scope="module")
def check_root(tmp_path_factory):
    root = tmp_path_factory.mktemp("machine-lab")
    (root / "tests").mkdir()
    (root / "tests" / "run.sh").write_text(CHECK)
    return root


@pytest.fixture(scope="module")
def machine(check_root) -> Iterator[str]:
    init_db()
    uid = random.randint(10_000_000, 99_000_000)
    lab = sysbox_lab(["pypi", "docker"], root=check_root)
    with Session(engine) as s:
        user = User(id=uid, username=f"sysbox{random.randint(0, 10**9)}", password_hash="x")
        s.add(user)
        s.commit()
        ws = containers.ensure_workspace(s, user, lab)
        name = ws.container_name
    _STATE.update(lab=lab, ws=ws)
    try:
        assert containers.wait_machine_ready(name)  # as a learner's terminal does: its own Docker starts first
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

        return _sysbox_ready() and bool(docker.from_env().images.get(base("kube")))
    except Exception:
        return False


@pytest.fixture(scope="module")
def kube_machine() -> Iterator[str]:
    init_db()
    uid = random.randint(10_000_000, 99_000_000)
    lab = sysbox_lab(["docker"])
    lab = lab.model_copy(update={"image": base("kube"),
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


@pytest.mark.docker
@needs_sysbox
def test_a_machine_check_sees_the_learners_own_containers(machine: str):
    from app import checker

    lab, ws = machine_fixture_state()
    chapter = lab.chapters[0].id
    res = checker.check_machine(lab, chapter, ws)
    assert res.results[0].passed is False and "No running container named hello-box" in res.results[0].message
    assert "/workspace root 700" in res.results[0].message  # the learner's folder, as root, tests root-only
    out = sh(machine, "docker run -d --name hello-box busybox:1.37 sleep 300")
    assert out.returncode == 0, out.stderr
    res = checker.check_machine(lab, chapter, ws)
    assert res.results[0].passed is True, res.output
    gone = subprocess.run(["docker", "exec", machine, "test", "-e", "/check"], capture_output=True)
    assert gone.returncode != 0  # the tests are removed after the check


@pytest.mark.docker
@needs_sysbox
def test_builds_and_containers_reach_pypi_through_the_proxy(machine: str):
    out = sh(machine, "mkdir -p /tmp/pb && cd /tmp/pb && printf 'FROM python:3.14-slim\\nRUN pip install -q --no-cache-dir six\\n'"
                      " > Dockerfile && docker build -q -t pb . && docker run --rm pb python -c 'import six; print(six.__version__)'",
             timeout=300)
    assert out.stdout.strip().endswith("1.17.0") or out.stdout.strip().split("\n")[-1].count(".") == 2, out.stdout + out.stderr
    cfg = sh(machine, "cat ~/.docker/config.json").stdout
    assert '"httpsProxy": "http://' in cfg and ":8888" in cfg


@pytest.mark.docker
@needs_sysbox
def test_the_learners_terminal_can_use_docker(machine: str):
    """The terminal is the way a learner drives Docker: its shell must have the docker group."""
    import time as _time

    lab, ws = machine_fixture_state()
    exec_id, raw, session_file = containers.open_shell(lab, ws)
    try:
        # The marker is computed by the shell, so the echo of the typed line cannot match it.
        raw.sendall(b"docker info --format x >/dev/null && echo DOCKER_$((40+2)) || echo DENIED_$((40+2))\n")
        raw.settimeout(1)
        seen, deadline = b"", _time.time() + 60
        while _time.time() < deadline and b"DOCKER_42" not in seen and b"DENIED_42" not in seen:
            try:
                seen += raw.recv(4096)
            except TimeoutError:
                pass
        assert b"DOCKER_42" in seen, seen.decode(errors="replace")[-400:]
    finally:
        containers.close_shell(ws.container_name, raw, session_file)


def breaks(name: str, times: int = 3) -> None:
    """The learner's breaks: the platform stops an idle machine and starts it again when they come back."""
    for _ in range(times):
        c = containers.client().containers.get(name)
        c.stop(timeout=10)
        c.start()
        assert containers.wait_machine_ready(name), sh(name, "tail -n 5 /var/log/dockerd.log").stdout


@pytest.mark.docker
@needs_sysbox
def test_docker_comes_back_after_every_break(machine: str):
    """Docker ends without tidying up when the machine stops, and its pid file survives in /run. The number in it soon
    belongs to another process, and dockerd then refused to start: from the second break on, a machine without Docker."""
    assert containers.wait_machine_ready(machine)
    sh(machine, "mkdir -p /tmp/b && cd /tmp/b && printf 'FROM scratch\\nCOPY hi.txt /\\n' > Dockerfile && echo hello > hi.txt "
                "&& docker build -q -t kept .")
    breaks(machine)
    out = sh(machine, "docker info --format '{{.ServerVersion}}'; docker images --format '{{.Repository}}'")
    assert out.returncode == 0 and "kept" in out.stdout.split(), out.stdout + out.stderr  # and what the learner built is there


@pytest.mark.docker
@pytest.mark.skipif(not _kube_ready(), reason="Sysbox or labbox/kube not available")
def test_kubernetes_comes_back_after_every_break(kube_machine: str):
    """The cluster comes back, with what the learner made in it."""
    assert containers.wait_machine_ready(kube_machine)
    out = sh(kube_machine, "kubectl create configmap kept --from-literal=a=b")
    assert out.returncode == 0, out.stderr
    breaks(kube_machine)
    out = sh(kube_machine, "kubectl get node lab --no-headers; kubectl get configmap kept -o jsonpath='{.data.a}'", timeout=150)
    assert " Ready " in out.stdout and out.stdout.endswith("b"), out.stdout + out.stderr
