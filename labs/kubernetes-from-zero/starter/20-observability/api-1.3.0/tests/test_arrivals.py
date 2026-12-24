"""Busboard's first tests. They run in the Dockerfile's test stage: docker build --target test ."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_every_route_is_on_the_board():
    routes = client.get("/api/arrivals").json()["routes"]
    assert [r["route"] for r in routes] == ["1", "4", "7", "9", "12", "15"]


def test_the_next_bus_comes_before_the_one_after():
    for r in client.get("/api/arrivals").json()["routes"]:
        assert 0 <= r["next_min"] < r["then_min"]


def test_metrics_count_requests():
    client.get("/api/arrivals")
    text = client.get("/metrics").text
    assert 'busboard_requests_total{path="/api/arrivals",status="200"}' in text
    assert "busboard_arrivals_age_seconds" in text
