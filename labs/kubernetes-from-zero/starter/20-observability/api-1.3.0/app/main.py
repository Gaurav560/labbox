"""Busboard API, version 1.3: the arrivals of Varunpur City Bus, served by FastAPI.

GET /              the board (a page that asks /api/arrivals every 5 seconds)
GET /api/arrivals  the next two buses on every route, as JSON: live from the feed worker (in Redis), or the timetable
GET /health        {"status": "ok"}: the process is alive
GET /health/ready  200 when the cache answers (the board's arrivals need nothing else), 503 when not
GET /api/config    the settings this copy runs with
GET /version       the version this image was built as
GET /api/stops     the stops, from Postgres (DATABASE_URL)
GET /api/deps      can this copy reach its database and its cache?
GET /metrics       Prometheus metrics: requests, their duration, and how old the arrivals are

Logs: one line per request, as text, or as JSON with LOG_FORMAT=json (each line: time, level, msg, method, path,
status, ms, request_id; the id comes from the X-Request-ID header, or a new one).

Configuration comes from the environment, never from the code: BOARD_CITY, BOARD_REFRESH_S (required) and
BUSBOARD_VERSION.

New in 1.1, for Kubernetes: the API starts even when the database does not answer yet. Compose started the database
first (depends_on); Kubernetes starts everything at once and keeps trying, so the app must not give up. Until the
database answers, /health/ready says 503 and no traffic is sent to this copy.

New in 1.2: readiness asks only about the cache. In 1.1 a database outage made every copy "not ready" at once, and the
whole board went dark, though arrivals never need the database. Now only /api/stops fails (503) without it.

New in 1.3: /metrics, for Prometheus. busboard_requests_total and busboard_request_seconds count and time requests by
path and status; busboard_arrivals_age_seconds says how old the arrivals in Redis are (the feed refreshes them every
2 seconds, so a growing age means the feed has stopped).
"""
import json
import logging
import os
import sys
import uuid
import socket
import time
from datetime import datetime
from pathlib import Path

import psycopg
import redis
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

HERE = Path(__file__).parent
CITY = os.environ.get("BOARD_CITY", "Varunpur")
REFRESH_S = int(os.environ["BOARD_REFRESH_S"])  # required: how often the board asks for arrivals
VERSION = os.environ.get("BUSBOARD_VERSION", "unknown")
# Where the database and the cache are: by name, on the network the containers share.
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:busboard@db:5432/postgres")
REDIS_URL = os.environ.get("REDIS_URL", "redis://cache:6379/0")
LOG_FORMAT = os.environ.get("LOG_FORMAT", "text")


class JsonFormatter(logging.Formatter):
    """One JSON object per line: what log collectors read without guessing."""

    def format(self, record: logging.LogRecord) -> str:
        line = {"time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname.lower(),
                "msg": record.getMessage()}
        line.update(getattr(record, "fields", {}))
        return json.dumps(line)


def _setup_logging() -> logging.Logger:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if LOG_FORMAT == "json" else logging.Formatter("%(levelname)s: %(message)s"))
    for name in ("busboard", "uvicorn", "uvicorn.error"):  # uvicorn's own lines in the same format
        lg = logging.getLogger(name)
        lg.handlers, lg.propagate = [handler], False
        lg.setLevel(logging.INFO)
    return logging.getLogger("busboard")


log = _setup_logging()

# Metrics. Paths are a fixed list, so that a stranger asking for /random-1, /random-2 ... cannot create endless series.
KNOWN_PATHS = {"/", "/api/arrivals", "/api/stops", "/api/config", "/api/deps", "/version", "/health", "/health/ready"}
REQUESTS = Counter("busboard_requests_total", "Requests served", ["path", "status"])
DURATION = Histogram("busboard_request_seconds", "Time to answer a request", ["path"])
ARRIVALS_AGE = Gauge("busboard_arrivals_age_seconds", "How old the arrivals in Redis are (-1: there are none)")

STOPS = [("1", "Railway Station"), ("1", "Clock Tower"), ("1", "Old Fort")]


def ensure_stops() -> None:
    """Make sure the stops table exists and has route 1's stops."""
    with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS stops (id serial PRIMARY KEY, route text NOT NULL, name text NOT NULL UNIQUE)")
        conn.cursor().executemany("INSERT INTO stops (route, name) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING", STOPS)


@asynccontextmanager
async def lifespan(app):
    """At start-up: prepare the stops table if the database answers. If not, start anyway (see the notes above)."""
    try:
        ensure_stops()
        log.info("stops table ready")
    except psycopg.Error as e:
        log.warning(f"database not reachable at start-up ({str(e).strip().splitlines()[0][:120]}); "
                    "/health/ready answers 503 until it is")
    yield


app = FastAPI(title="Busboard API", version=VERSION, lifespan=lifespan)


@app.middleware("http")
async def access_log(request: Request, call_next):
    """One line per request, with the id that ties it to the same request in nginx's log."""
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    start = time.monotonic()
    response = await call_next(request)
    ms = round((time.monotonic() - start) * 1000, 1)
    path = request.url.path if request.url.path in KNOWN_PATHS else "other"
    if path not in ("/health", "/health/ready"):
        REQUESTS.labels(path, str(response.status_code)).inc()
        DURATION.labels(path).observe(ms / 1000)
    if request.url.path not in ("/health", "/health/ready", "/metrics"):  # probes and scrapes would drown the rest
        fields = {"method": request.method, "path": request.url.path, "status": response.status_code, "ms": ms, "request_id": rid}
        log.info("request", extra={"fields": fields}) if LOG_FORMAT == "json" else log.info(
            f"{request.method} {request.url.path} {response.status_code} {ms} ms id={rid}")
    response.headers["X-Request-ID"] = rid
    return response


def load_routes() -> list[dict]:
    return json.loads((HERE / "routes.json").read_text())["routes"]


def timetable() -> list[dict]:
    now = time.time() / 60
    board = []
    for r in load_routes():
        wait = (r["offset_min"] - now) % r["every_min"]
        board.append({"route": r["route"], "name": r["name"], "next_min": int(wait), "then_min": int(wait + r["every_min"])})
    return board


@app.get("/api/arrivals")
def arrivals() -> dict:
    """Live arrivals from the feed worker when it is running (it refreshes them every 2 seconds), else the timetable."""
    answer = {"city": CITY, "updated": datetime.now().strftime("%H:%M:%S"), "served_by": socket.gethostname()}
    try:
        live = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2).get("board:arrivals")
    except Exception:
        live = None
    if live:
        data = json.loads(live)
        return answer | {"source": "live", "age_s": round(time.time() - data["at"], 1), "routes": data["routes"]}
    return answer | {"source": "timetable", "routes": timetable()}


@app.get("/metrics")
def metrics() -> Response:
    """Prometheus' text format. The arrivals' age is measured at each scrape."""
    try:
        live = redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2).get("board:arrivals")
        ARRIVALS_AGE.set(round(time.time() - json.loads(live)["at"], 1) if live else -1)
    except Exception:
        ARRIVALS_AGE.set(-1)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    return {"city": CITY, "refresh_s": REFRESH_S}


@app.get("/version")
def version() -> dict:
    return {"version": VERSION}


@app.get("/api/stops")
def stops(response: Response):
    try:
        ensure_stops()  # the database may have come up after this copy started
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
            rows = conn.execute("SELECT route, name FROM stops ORDER BY id").fetchall()
    except psycopg.Error:
        response.status_code = 503  # this one feature needs the database; the rest of the board does not
        return {"error": "stops are unavailable: the database does not answer"}
    return [{"route": r, "name": n} for r, n in rows]


@app.get("/api/deps")
def deps() -> dict:
    """Each dependency: "ok", or the error that says why not."""
    out = {}
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        out["db"] = "ok"
    except Exception as e:
        out["db"] = f"{type(e).__name__}: {str(e).strip().splitlines()[0][:120]}"
    try:
        redis.Redis.from_url(REDIS_URL, socket_connect_timeout=3).ping()
        out["cache"] = "ok"
    except Exception as e:
        out["cache"] = f"{type(e).__name__}: {str(e)[:120]}"
    return out


@app.get("/health/ready")
def ready(response: Response) -> dict:
    """Ready means: this copy can serve the board, which needs the cache. The database's state is reported, not required."""
    status = deps()
    if status["cache"] != "ok":
        response.status_code = 503
    return status


PAGE = """<!doctype html><meta charset="utf-8"><title>Busboard</title>
<style>body{background:#111;color:#ffb000;font:20px monospace;margin:2em}h1{font-size:26px}td{padding:4px 18px}
.dim{color:#996a00}</style><h1 id="t">Busboard</h1><table id="b"></table><p class="dim" id="u"></p>
<script>async function tick(){try{const d=await (await fetch('api/arrivals')).json();
document.getElementById('t').textContent=d.city+' City Bus: next buses';
document.getElementById('b').innerHTML=d.routes.map(r=>`<tr><td>${r.route}</td><td>${r.name}</td><td>${r.next_min} min</td><td class=dim>then ${r.then_min} min</td></tr>`).join('');
X}catch(e){document.getElementById('u').textContent='arrivals frozen: '+e}}
tick();setInterval(tick,REFRESH)</script>"""


@app.get("/", response_class=HTMLResponse)
def board() -> str:
    return PAGE.replace("REFRESH", str(REFRESH_S * 1000))
