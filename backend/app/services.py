"""Per-user lab networks and service containers (databases, caches...). v2 spec section 4.1.

A lab with services gets a private Docker network, labnet-u{user}-{lab}, with no internet
(unless the lab asks for it). Each service is a container on it that the workspace reaches by
the service name (db:5432). Everything here is blocking: call it via asyncio.to_thread.
"""
import ipaddress
import logging
import random
import re
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from docker.errors import APIError, NotFound
from docker.models.containers import Container
from docker.models.networks import Network
from docker.types import IPAMConfig, IPAMPool
from fastapi import HTTPException

from . import workspace_files
from .config import get_settings
from .labs import LabConfig, Service
from .models import Workspace

log = logging.getLogger(__name__)

READY_TIMEOUT_SECONDS = 90
READY_POLL_SECONDS = 0.5
WORKSPACE_ALIAS = "workspace"  # how services and the live checker reach the workspace
# Labs with llm.enabled reach the LLM gateway as http://gateway:9000 through a tiny relay: the lab
# network has no way out, so the relay sits on it and on Docker's bridge, and forwards one port only.
GATEWAY_ALIAS = "gateway"
LAB_SUBNET_PREFIX = 28  # 14 usable addresses per lab network: workspace, services, checker, relay
RELAY_IMAGE = "alpine/socat:1.8.0.3"
# The package proxy (item 5, 5 December; images/egress): a machine with workspace.packages reaches its registries as
# http://packages:8888 and nothing else on the internet.
EGRESS_IMAGE = "labbox/egress:v1"
EGRESS_ALIAS = "packages"
EGRESS_PORT = 8888
# Sysbox machines (runtime: sysbox) pull Docker images through one shared pull-through cache of Docker Hub: Docker Hub
# limits anonymous pulls per address, and every machine on the server shares one. The cache joins each such lab network
# as http://mirror:5000 (the inner Docker's registry-mirrors, images/docker/daemon.json).
MIRROR_ALIAS = "mirror"
MIRROR_PORT = 5000
MIRROR_IMAGE = "registry:3"

ServiceState = Literal["running", "starting", "stopped", "missing"]


def _client():
    from .containers import client  # containers imports this module

    return client()


def _labels(kind: str, ws: Workspace, extra: dict[str, str] | None = None) -> dict[str, str]:
    from .containers import instance_labels

    return {"labbox": "true", "labbox.kind": kind, "labbox.user": str(ws.user_id), "labbox.lab": ws.lab_id,
            **instance_labels(), **(extra or {})}


def lab_network_name(user_id: int, lab_id: str) -> str:
    from .containers import instance_tag

    return f"labnet-{instance_tag()}u{user_id}-{lab_id}"


def network_name(ws: Workspace) -> str:
    return lab_network_name(ws.user_id, ws.lab_id)


def service_container_name(ws: Workspace, svc: Service) -> str:
    return f"{ws.container_name}-{svc.name}"


def data_dir(ws: Workspace, svc: Service) -> Path:
    """Next to the workspace folder, not inside it: database files never show up in /workspace."""
    return Path(f"{ws.volume_path}.services") / svc.name


def remove_for_good(c: Container) -> None:
    """A container and the nameless volume that its image asked for. Postgres, Redis and others ask for one, and Docker keeps it for ever when only the
    container goes: two days of tests had left 5,274 of them behind (25 December), and on a server they fill the disk. What a learner keeps lies in
    folders of its own (Service.data), never in such a volume."""
    c.remove(force=True, v=True)


def _get(name: str) -> Container | None:
    try:
        return _client().containers.get(name)
    except NotFound:
        return None


# ---------- network ----------


def ensure_network(lab: LabConfig, ws: Workspace) -> Network | None:
    if not lab.uses_lab_network:
        return None
    name = network_name(ws)
    try:
        return _client().networks.get(name)
    except NotFound:
        pass
    internal = not (lab.workspace.network == "lab" and lab.workspace.network_egress)
    for _ in range(8):  # a subnet picked at the same moment by another request: pick again
        subnet = _free_subnet()
        ipam = IPAMConfig(pool_configs=[IPAMPool(subnet=subnet)]) if subnet else None
        try:
            net = _client().networks.create(name, driver="bridge", internal=internal, labels=_labels("network", ws), ipam=ipam)
            log.info("Created network %s (internal=%s, %s)", name, internal, subnet or "Docker's pool")
            return net
        except APIError as e:
            if e.status_code == 409:  # created by another request at the same moment
                return _client().networks.get(name)
            if subnet and "overlap" in str(e.explanation or e).lower():
                continue
            raise
    raise HTTPException(503, "Could not find a free network for your machine. Try again in a moment.")


def _free_subnet() -> str | None:
    """A small subnet for one lab network from LAB_SUBNET_POOL. Docker's default pool hands out a /16
    per network and runs out after about 30; a lab needs a handful of addresses, so a /28 is plenty.
    The search starts at a random place: from the first subnet on, learners who open a lab in the same second
    all picked the same one, and 23 of 30 got an error (measured 24 December)."""
    pool_cidr = get_settings().LAB_SUBNET_POOL
    if not pool_cidr:
        return None
    pool = ipaddress.ip_network(pool_cidr)
    used = set()
    for n in _client().networks.list():
        for cfg in (n.attrs.get("IPAM") or {}).get("Config") or []:
            try:
                used.add(ipaddress.ip_network(cfg.get("Subnet", ""), strict=False))
            except ValueError:
                pass
    count, size = 2 ** (LAB_SUBNET_PREFIX - pool.prefixlen), 2 ** (pool.max_prefixlen - LAB_SUBNET_PREFIX)
    first = random.randrange(count)
    for i in range(count):
        candidate = ipaddress.ip_network((int(pool.network_address) + (first + i) % count * size, LAB_SUBNET_PREFIX))
        if not any(candidate.overlaps(u) for u in used):
            return str(candidate)
    raise HTTPException(503, "All lab networks are in use. Ask an admin to clean up old networks.")


def networking_config(ws: Workspace, alias: str) -> dict:
    return {network_name(ws): _client().api.create_endpoint_config(aliases=[alias])}


def attach(container: Container, ws: Workspace, alias: str) -> None:
    """Connect an existing container to the lab network (idempotent)."""
    net = _client().networks.get(network_name(ws))
    container.reload()
    if network_name(ws) in container.attrs["NetworkSettings"]["Networks"]:
        return
    net.connect(container, aliases=[alias])


# ---------- services ----------


def _create_service(lab: LabConfig, ws: Workspace, svc: Service) -> Container:
    volumes = {}
    if svc.data:
        folder = data_dir(ws, svc)
        folder.mkdir(parents=True, exist_ok=True)
        workspace_files.chown(folder.parent)
        workspace_files.chown(folder)
        volumes[str(folder)] = {"bind": svc.data, "mode": "rw"}
    c = _client().containers.run(
        image=svc.image,
        name=service_container_name(ws, svc),
        detach=True,
        labels=_labels("service", ws, {"labbox.service": svc.name}),
        hostname=svc.name,
        network=network_name(ws),
        networking_config=networking_config(ws, svc.name),
        environment=svc.env,
        command=svc.command,
        user=None if svc.user == "default" else svc.user,
        cap_drop=["ALL"],
        cap_add=svc.cap_add or None,
        security_opt=["no-new-privileges:true"],
        nano_cpus=int(svc.resources.cpus * 1e9),
        mem_limit=svc.resources.memory,
        memswap_limit=svc.resources.memory,
        pids_limit=svc.resources.pids_limit,
        volumes=volumes,
        runtime=get_settings().CONTAINER_RUNTIME or None,
    )
    log.info("Created service %s from %s", c.name, svc.image)
    return c


def _wait_ready(lab: LabConfig, ws: Workspace, wanted: list[Service] | None = None) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    for svc in lab.services if wanted is None else wanted:
        if not svc.ready:
            continue
        while True:
            c = _get(service_container_name(ws, svc))
            if c is not None:
                c.reload()
                if c.status == "exited":
                    logs = c.logs(tail=20).decode(errors="replace")
                    raise HTTPException(500, f"Service {svc.name} stopped while starting:\n{logs}")
                try:
                    if c.exec_run(svc.ready, user=None if svc.user == "default" else svc.user).exit_code == 0:
                        break
                except APIError:
                    pass  # not running yet
            if time.monotonic() > deadline:
                raise HTTPException(500, f"Service {svc.name} did not become ready in {READY_TIMEOUT_SECONDS} s")
            time.sleep(READY_POLL_SECONDS)


def relay_name(ws: Workspace) -> str:
    return f"{ws.container_name}-gateway"


def _ensure_relay(lab: LabConfig, ws: Workspace) -> None:
    if not lab.llm.enabled:
        return
    from . import llm_gateway

    port = get_settings().LLM_GATEWAY_PORT
    command = [f"TCP-LISTEN:{port},fork,reuseaddr,backlog=512", f"TCP:{llm_gateway.bind_host()}:{port}"]
    c = _get(relay_name(ws))
    if c is not None and c.attrs["Config"]["Cmd"] != command:  # from an earlier release, or for another gateway address
        remove_for_good(c)
        c = None
    if c is not None:
        if c.status != "running":
            c.start()
        return
    # socat makes one process per call. When it may not make another one, it ends, and until 24 December that was final: with
    # a limit of 64, a learner who sent 80 calls at once had no model at all until the lab was opened again. 300 fit now
    # (about 40 MB), and a relay that ends is started again by Docker at once.
    c = _client().containers.run(
        image=RELAY_IMAGE,
        name=relay_name(ws),
        detach=True,
        labels=_labels("relay", ws),
        command=command,
        restart_policy={"Name": "on-failure"},
        network=network_name(ws),
        networking_config=networking_config(ws, GATEWAY_ALIAS),
        user="65534:65534",
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],
        read_only=True,
        nano_cpus=int(0.25e9),
        mem_limit="96m",
        memswap_limit="96m",
        pids_limit=300,
    )
    _client().networks.get("bridge").connect(c)  # the only way out, and it only forwards to the gateway
    log.info("Created LLM relay %s", c.name)


def egress_name(ws: Workspace) -> str:
    return f"{ws.container_name}-packages"


# A private address is never a package registry. It is a container or a pod inside the learner's machine, and without this
# `curl http://<the pod's address>` answered "403 Filtered", the package proxy's words.
PRIVATE_ADDRESSES = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")


def proxy_env(lab: LabConfig) -> dict[str, str]:
    """The workspace's environment for the package proxy: pip, npm and go use it; the lab's own services, the gateway,
    the machine itself and what runs inside it are reached directly."""
    if not lab.workspace.packages:
        return {}
    url = f"http://{EGRESS_ALIAS}:{EGRESS_PORT}"
    direct = ",".join(["localhost", "127.0.0.1", WORKSPACE_ALIAS, GATEWAY_ALIAS, MIRROR_ALIAS, *[s.name for s in lab.services], *PRIVATE_ADDRESSES])
    return {"HTTP_PROXY": url, "HTTPS_PROXY": url, "http_proxy": url, "https_proxy": url,
            "NO_PROXY": direct, "no_proxy": direct}


def _ensure_egress(lab: LabConfig, ws: Workspace) -> None:
    if not lab.workspace.packages:
        return
    c = _get(egress_name(ws))
    if c is not None:
        if c.status != "running":
            c.start()
        return
    c = _client().containers.run(
        image=EGRESS_IMAGE,
        name=egress_name(ws),
        detach=True,
        labels=_labels("egress", ws),
        environment={"LB_ALLOW": " ".join(lab.workspace.packages)},
        network=network_name(ws),
        networking_config=networking_config(ws, EGRESS_ALIAS),
        user="65534:65534",
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],
        read_only=True,
        tmpfs={"/tmp": "size=1m"},
        nano_cpus=int(0.25e9),
        mem_limit="32m",
        memswap_limit="32m",
        pids_limit=64,
    )
    _client().networks.get("bridge").connect(c)  # its way out; it lets through only the lab's package registries
    log.info("Created package proxy %s (%s)", c.name, " ".join(lab.workspace.packages))


def mirror_name() -> str:
    from .containers import instance_tag

    return f"labbox-{instance_tag()}docker-mirror"


def _ensure_mirror() -> Container:
    """The shared Docker Hub cache, created once (on Docker's network: its way out) and started when stopped."""
    from . import shared
    from .containers import instance_labels

    with shared.lock("docker-mirror", wait=60):
        c = _get(mirror_name())
        if c is not None:
            if c.status != "running":
                c.start()
            return c
        s = get_settings()
        env = {"REGISTRY_PROXY_REMOTEURL": "https://registry-1.docker.io", "REGISTRY_STORAGE_DELETE_ENABLED": "true",
               "OTEL_TRACES_EXPORTER": "none"}
        if s.DOCKERHUB_USERNAME and s.DOCKERHUB_TOKEN:  # a Docker Hub account raises the pull limit (optional)
            env |= {"REGISTRY_PROXY_USERNAME": s.DOCKERHUB_USERNAME, "REGISTRY_PROXY_PASSWORD": s.DOCKERHUB_TOKEN}
        c = _client().containers.run(
            image=MIRROR_IMAGE,
            name=mirror_name(),
            detach=True,
            labels={"labbox": "true", "labbox.kind": "mirror", **instance_labels()},
            environment=env,
            volumes={mirror_name(): {"bind": "/var/lib/registry", "mode": "rw"}},
            restart_policy={"Name": "unless-stopped"},
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            read_only=True,
            tmpfs={"/tmp": "size=16m"},
            nano_cpus=int(0.5e9),
            mem_limit="256m",
            memswap_limit="256m",
            pids_limit=128,
        )
        log.info("Created the Docker Hub cache %s", c.name)
        return c


def _attach_mirror(lab: LabConfig, ws: Workspace) -> None:
    if lab.runtime != "sysbox" or not lab.uses_lab_network:
        return
    attach(_ensure_mirror(), ws, MIRROR_ALIAS)


def detach_mirror(net: Network) -> None:
    """Before a lab network is removed: the shared cache leaves it (Docker refuses to remove a network in use)."""
    try:
        net.disconnect(mirror_name(), force=True)
    except (NotFound, APIError):
        pass


def ensure_services(lab: LabConfig, ws: Workspace, upto: int | None = None, replace: bool = True,
                    forget: Callable[[], None] | None = None) -> bool:
    """Network up, every service created and running, and ready (call before the workspace starts). With upto (the
    furthest chapter the learner reached), a service with from_chapter waits until they reach that chapter.
    A service of an earlier release is replaced (with replace=False only if it does not run). forget: called once, before
    the first thing goes that chapter setups had put into a service, so that they run again even if something fails after
    that. True when that happened."""
    ensure_network(lab, ws)
    _ensure_relay(lab, ws)
    _ensure_egress(lab, ws)
    _attach_mirror(lab, ws)
    wanted = lab.services_upto(upto)
    lost = False

    def losing() -> None:
        nonlocal lost
        if not lost and forget:
            forget()
        lost = True

    for svc in wanted:
        c = _get(service_container_name(ws, svc))
        if c is not None and (replace or c.status != "running") and _of_earlier_release(c, svc):
            log.info("Replacing service %s: %s is now %s", c.name, c.attrs["Config"]["Image"], svc.image)
            if c.status == "running":
                c.stop(timeout=10)  # databases get time to shut down cleanly
            if not svc.data:
                losing()
            remove_for_good(c)
            c = None
        if c is None:
            if old := _other_version(ws, svc):
                losing()
                _set_old_data_aside(ws, svc, old)
            _create_service(lab, ws, svc)
        elif c.status != "running":
            c.start()
            log.info("Started service %s", c.name)
    _wait_ready(lab, ws, wanted)
    return lost


def _of_earlier_release(c: Container, svc: Service) -> bool:
    """Created from another image, with another command or another data path than the lab asks for today."""
    config = c.attrs.get("Config") or {}
    paths = {m.get("Destination") for m in c.attrs.get("Mounts") or []}
    return (config.get("Image") != svc.image or bool(svc.command and list(svc.command) != config.get("Cmd"))
            or bool(svc.data and svc.data not in paths))


OLD_DATA_MARK = "SET_ASIDE"


def _other_version(ws: Workspace, svc: Service) -> str | None:
    """The Postgres version that wrote the service's files, if today's image cannot read them: Postgres keeps its files in
    the format of one major version and refuses to start on another's."""
    major = re.match(r"postgres:(\d+)", svc.image)
    folder = data_dir(ws, svc)
    if not svc.data or not major or not folder.is_dir():
        return None
    found = set()
    for mark in (folder / "PG_VERSION", *folder.glob("*/docker/PG_VERSION")):  # up to version 17, and from 18 on
        try:
            found.add(mark.read_text(encoding="ascii").strip())
        except OSError:
            pass
    return None if not found or major[1] in found else max(found)


def _set_old_data_aside(ws: Workspace, svc: Service, version: str) -> None:
    """When a release raises the version, the old files move to <service>.pg<version> beside the new folder and the chapter
    setups fill the new database. (jobs.old_data_job removes them after two weeks, Reset lab at once.)"""
    folder = data_dir(ws, svc)
    aside = folder.with_name(f"{svc.name}.pg{version}")
    if aside.exists():
        aside = folder.with_name(f"{aside.name}-{int(time.time())}")
    folder.rename(aside)
    (aside / OLD_DATA_MARK).write_text(f"Replaced by {svc.image}.\n", encoding="utf-8")
    log.info("Set %s aside as %s: %s cannot read the files of version %s", folder, aside.name, svc.image, version)


def old_data_folders(services_dir: Path) -> list[Path]:
    """Database files set aside in one lab's services folder."""
    return [p.parent for p in services_dir.glob(f"*/{OLD_DATA_MARK}")]


def all_running(lab: LabConfig, ws: Workspace, upto: int | None = None) -> bool:
    for svc in lab.services_upto(upto):
        c = _get(service_container_name(ws, svc))
        if c is None or c.status != "running":
            return False
    return True


def stop_services(lab: LabConfig, ws: Workspace) -> None:
    relay = _get(relay_name(ws)) if lab.llm.enabled else None
    if relay is not None and relay.status == "running":
        relay.stop(timeout=2)
    egress = _get(egress_name(ws)) if lab.workspace.packages else None
    if egress is not None and egress.status == "running":
        egress.stop(timeout=2)
    for svc in lab.services:
        c = _get(service_container_name(ws, svc))
        if c is not None and c.status == "running":
            c.stop(timeout=10)  # databases get time to shut down cleanly
            log.info("Stopped service %s", c.name)


def remove_services(lab: LabConfig, ws: Workspace, wipe_data: bool) -> None:
    """Used by reset: containers go, and with wipe_data their data folders too."""
    relay = _get(relay_name(ws)) if lab.llm.enabled else None
    if relay is not None:
        remove_for_good(relay)
    egress = _get(egress_name(ws)) if lab.workspace.packages else None
    if egress is not None:
        remove_for_good(egress)
    for svc in lab.services:
        c = _get(service_container_name(ws, svc))
        if c is not None:
            remove_for_good(c)
        if wipe_data and svc.data:
            shutil.rmtree(data_dir(ws, svc), ignore_errors=True)
    if wipe_data:
        for folder in old_data_folders(Path(f"{ws.volume_path}.services")):
            shutil.rmtree(folder, ignore_errors=True)


def service_states(lab: LabConfig, ws: Workspace, upto: int | None = None) -> list[dict]:
    """Each service's state; one that waits for a later chapter (from_chapter) is left out until it exists."""
    out = []
    wanted = {s.name for s in lab.services_upto(upto)}
    for svc in lab.services:
        c = _get(service_container_name(ws, svc))
        if c is None and svc.name not in wanted:
            continue
        state: ServiceState = "missing" if c is None else "running" if c.status == "running" else "stopped"
        out.append({"name": svc.name, "status": state})
    return out


def container_ip(name: str, prefer_network: str | None = None) -> str | None:
    """IP of a running container, on the lab network if it has one (used by the preview proxy)."""
    c = _get(name)
    if c is None or c.status != "running":
        return None
    nets: dict = c.attrs["NetworkSettings"]["Networks"]
    if prefer_network and nets.get(prefer_network, {}).get("IPAddress"):
        return nets[prefer_network]["IPAddress"]
    for n in nets.values():
        if n.get("IPAddress"):
            return n["IPAddress"]
    return None
