"""Two clerks, one umbrella: a race for POST /claims. Run it with: python -m pytest -q test_claims.py"""
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor

os.environ["LOSTDESK_DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/race.db"  # never the real lostdesk.db

from fastapi.testclient import TestClient

from main import app


def sign_in(client, username, password):
    answer = client.post("/token", data={"username": username, "password": password})
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


def test_two_clerks_cannot_claim_the_same_item():
    with TestClient(app) as client, ThreadPoolExecutor(2) as clerks:
        meera = sign_in(client, "meera", "riverside-umbrella-42")
        arjun = sign_in(client, "arjun", "airport-keys-77")
        for number in range(1, 11):
            item = client.post("/items", json={"title": "black umbrella", "station": "Riverside"}, headers=meera).json()
            reports = [
                client.post("/reports", json={"title": "my umbrella", "contact": "98200 11111"}).json() for _ in range(2)
            ]

            def claim(clerk, report):
                body = {"item_id": item["id"], "report_id": report["id"]}
                return client.post("/claims", json=body, headers=clerk).status_code

            answers = list(clerks.map(claim, [meera, arjun], reports))
            assert sorted(answers) == [201, 409], f"race {number}: one clerk must get 201 and the other 409"
