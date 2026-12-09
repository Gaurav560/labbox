"""Busboard, the prototype with a cache: the live arrivals board of Varunpur City Bus, in one file.

Only Python's standard library, so it runs in a plain python image with nothing installed.
GET /              the board (a page that asks /api/arrivals every 5 seconds)
GET /api/arrivals  the next two buses on every route, as JSON
GET /health        "ok"
The routes come from routes.json, read again on every request: edit the file and the board changes.
Every answer is also written to a small cache file in CACHE_DIR (/tmp unless set), as a real board does so that
it can show the last arrivals it knew if the data stops coming.
"""
import json
import os
import socket
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
CITY = os.environ.get("BOARD_CITY", "Varunpur")
BIND = os.environ.get("BIND", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
CACHE = Path(os.environ.get("CACHE_DIR", "/tmp")) / "busboard-cache.json"


def load_routes() -> list[dict]:
    return json.loads((HERE / "routes.json").read_text())["routes"]


def arrivals() -> dict:
    """Buses leave every `every_min` minutes, each route at its own offset: the next two, counted from now."""
    now = time.time() / 60
    board = []
    for r in load_routes():
        wait = (r["offset_min"] - now) % r["every_min"]
        board.append({"route": r["route"], "name": r["name"], "next_min": int(wait), "then_min": int(wait + r["every_min"])})
    answer = {"city": CITY, "updated": datetime.now().strftime("%H:%M:%S"), "served_by": socket.gethostname(), "routes": board}
    CACHE.write_text(json.dumps(answer))  # the last arrivals, kept in case the data stops coming
    return answer


PAGE = """<!doctype html><meta charset="utf-8"><title>Busboard</title>
<style>body{background:#111;color:#ffb000;font:20px monospace;margin:2em}h1{font-size:26px}td{padding:4px 18px}
.dim{color:#996a00}</style><h1 id="t">Busboard</h1><table id="b"></table><p class="dim" id="u"></p>
<script>async function tick(){try{const d=await (await fetch('api/arrivals')).json();
document.getElementById('t').textContent=d.city+' City Bus: next buses';
document.getElementById('b').innerHTML=d.routes.map(r=>`<tr><td>${r.route}</td><td>${r.name}</td><td>${r.next_min} min</td><td class=dim>then ${r.then_min} min</td></tr>`).join('');
document.getElementById('u').textContent='updated '+d.updated+' by '+d.served_by}catch(e){document.getElementById('u').textContent='arrivals frozen: '+e}}
tick();setInterval(tick,5000)</script>"""


class Board(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/arrivals"):
            body, kind = json.dumps(arrivals()).encode(), "application/json"
        elif self.path.startswith("/health"):
            body, kind = b"ok", "text/plain"
        elif self.path == "/":
            body, kind = PAGE.encode(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # one short line per request
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    print(f"Busboard for {CITY} listening on {BIND}:{PORT}", flush=True)
    ThreadingHTTPServer((BIND, PORT), Board).serve_forever()
