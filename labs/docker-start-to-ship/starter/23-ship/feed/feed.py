"""Busboard's feed worker, version 2.2: every 2 seconds it reads the buses' positions and publishes the arrivals.

The positions are simulated (a real worker would call the GPS provider). Each bus's last position is kept in Redis
for 90 seconds (a bus that stops reporting disappears from the map by itself), and the arrivals for the board are
written to the key board:arrivals with the time they were made, so the API can tell how fresh they are.
On SIGTERM it finishes the current round and stops.
It needs the GPS provider's token, read from FEED_TOKEN_FILE (default /run/secrets/feed_token), never from an
environment variable. LEAK_MB_PER_ROUND (0 unless set) replays an old bug: it keeps that many MB more every round and never lets go.
"""
import json
import os
import random
import signal
import time
from pathlib import Path

import redis

REDIS_URL = os.environ.get("REDIS_URL", "redis://cache:6379/0")
TOKEN_FILE = Path(os.environ.get("FEED_TOKEN_FILE", "/run/secrets/feed_token"))
if not TOKEN_FILE.exists() or not TOKEN_FILE.read_text().strip():
    raise SystemExit(f"feed: no GPS provider token at {TOKEN_FILE}: give the container the feed_token secret")
ROUTES = json.loads((Path(__file__).parent / "routes.json").read_text())["routes"]
BUSES = [f"VCB-{100 + i}" for i in range(40)]
LEAK_MB = int(os.environ.get("LEAK_MB_PER_ROUND", "0"))
leaked = []

running = True


def stop(signum, frame):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)


def arrivals() -> list[dict]:
    now = time.time() / 60
    out = []
    for r in ROUTES:
        wait = (r["offset_min"] - now) % r["every_min"]
        out.append({"route": r["route"], "name": r["name"], "next_min": int(wait), "then_min": int(wait + r["every_min"])})
    return out


db = redis.Redis.from_url(REDIS_URL)
print(f"feed worker started, publishing to {REDIS_URL}", flush=True)
rounds = 0
while running:
    try:
        pipe = db.pipeline()
        for bus in BUSES:
            route = random.choice(ROUTES)["route"]
            pipe.set(f"bus:{bus}", json.dumps({"route": route, "lat": 21.17 + random.random() / 50,
                                                "lon": 72.83 + random.random() / 50}), ex=90)
        pipe.set("board:arrivals", json.dumps({"at": time.time(), "routes": arrivals()}))
        pipe.execute()
        rounds += 1
        if LEAK_MB:
            leaked.append(b"x" * (LEAK_MB * 1024 * 1024))  # the bug: kept for ever
            print(f"round {rounds}: holding {LEAK_MB * len(leaked)} MB it never needed", flush=True)
        if rounds % 30 == 1:
            print(f"round {rounds}: {len(BUSES)} buses, arrivals published", flush=True)
    except redis.RedisError as e:
        print(f"cache not reachable ({e}); trying again", flush=True)
    time.sleep(2)
print("feed worker stopped cleanly", flush=True)
