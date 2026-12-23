"""Learners who open a lab in the same second each get their own network (24 December: 23 of 30 got an error)."""
import ipaddress
from types import SimpleNamespace

import pytest
from docker.errors import APIError, NotFound
from fastapi import HTTPException

from app import services
from app.config import get_settings
from app.models import Workspace


class Networks:
    """Docker, seen by requests that all looked before any of them created a network."""

    def __init__(self, taken: list[str]):
        self.before = [ipaddress.ip_network(t) for t in taken]
        self.taken = list(self.before)

    def get(self, name: str):
        raise NotFound("no such network")

    def list(self):
        return [SimpleNamespace(attrs={"IPAM": {"Config": [{"Subnet": str(n)}]}}) for n in self.before]

    def create(self, name, ipam, **kw):
        subnet = ipaddress.ip_network(ipam["Config"][0]["Subnet"])
        if any(subnet.overlaps(t) for t in self.taken):
            raise APIError("bad request", explanation="Pool overlaps with other one on this address space")
        self.taken.append(subnet)
        return SimpleNamespace(name=name)


def docker_with(monkeypatch, *taken: str) -> Networks:
    nets = Networks(list(taken))
    monkeypatch.setattr(services, "_client", lambda: SimpleNamespace(networks=nets))
    return nets


def test_sixty_learners_in_the_same_second_all_get_a_network(monkeypatch):
    nets = docker_with(monkeypatch, "10.88.0.0/28")
    lab = SimpleNamespace(uses_lab_network=True, workspace=SimpleNamespace(network="lab", network_egress=False))
    for i in range(60):
        services.ensure_network(lab, Workspace(user_id=i, lab_id="python-basics", container_name=f"lab-u{i}", volume_path="/nowhere"))
    assert len(nets.taken) == 61
    pool = ipaddress.ip_network(get_settings().LAB_SUBNET_POOL)
    assert all(n.prefixlen == services.LAB_SUBNET_PREFIX and n.subnet_of(pool) for n in nets.taken)


def test_the_last_free_subnet_is_found_and_a_full_pool_says_so(monkeypatch):
    monkeypatch.setattr(get_settings(), "LAB_SUBNET_POOL", "10.88.0.0/26")  # four subnets
    docker_with(monkeypatch, "10.88.0.0/28", "10.88.0.16/28", "10.88.0.48/28")
    assert {services._free_subnet() for _ in range(20)} == {"10.88.0.32/28"}
    docker_with(monkeypatch, "10.88.0.0/26")
    with pytest.raises(HTTPException) as e:
        services._free_subnet()
    assert e.value.status_code == 503
