"""Busboard API, version 0.4: the arrivals of Varunpur City Bus, served by FastAPI.

GET /              the board (a page that asks /api/arrivals every 5 seconds)
GET /api/arrivals  the next two buses on every route, as JSON
GET /health        {"status": "ok"}
GET /api/config    the settings this copy runs with
GET /version       the version this image was built as

Configuration comes from the environment, never from the code: BOARD_CITY, BOARD_REFRESH_S (required) and
BUSBOARD_VERSION.
"""
import json
import os
import socket
import time
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

HERE = Path(__file__).parent
CITY = os.environ.get("BOARD_CITY", "Varunpur")
REFRESH_S = int(os.environ["BOARD_REFRESH_S"])  # required: how often the board asks for arrivals
VERSION = os.environ.get("BUSBOARD_VERSION", "unknown")

app = FastAPI(title="Busboard API", version=VERSION)


def load_routes() -> list[dict]:
    return json.loads((HERE / "routes.json").read_text())["routes"]


@app.get("/api/arrivals")
def arrivals() -> dict:
    now = time.time() / 60
    board = []
    for r in load_routes():
        wait = (r["offset_min"] - now) % r["every_min"]
        board.append({"route": r["route"], "name": r["name"], "next_min": int(wait), "then_min": int(wait + r["every_min"])})
    return {"city": CITY, "updated": datetime.now().strftime("%H:%M:%S"), "served_by": socket.gethostname(), "routes": board}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    return {"city": CITY, "refresh_s": REFRESH_S}


@app.get("/version")
def version() -> dict:
    return {"version": VERSION}


PAGE = """<!doctype html><meta charset="utf-8"><title>Busboard</title>
<style>body{background:#111;color:#ffb000;font:20px monospace;margin:2em}h1{font-size:26px}td{padding:4px 18px}
.dim{color:#996a00}</style><h1 id="t">Busboard</h1><table id="b"></table><p class="dim" id="u"></p>
<script>async function tick(){try{const d=await (await fetch('api/arrivals')).json();
document.getElementById('t').textContent=d.city+' City Bus: next buses';
document.getElementById('b').innerHTML=d.routes.map(r=>`<tr><td>${r.route}</td><td>${r.name}</td><td>${r.next_min} min</td><td class=dim>then ${r.then_min} min</td></tr>`).join('');
document.getElementById('u').textContent='updated '+d.updated+' by '+d.served_by}catch(e){document.getElementById('u').textContent='arrivals frozen: '+e}}
tick();setInterval(tick,REFRESH)</script>"""


@app.get("/", response_class=HTMLResponse)
def board() -> str:
    return PAGE.replace("REFRESH", str(REFRESH_S * 1000))
