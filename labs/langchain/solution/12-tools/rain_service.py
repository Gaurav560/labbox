"""A small weather service for this lesson. It runs on your own lab machine, because the lab has no way to the internet.

It knows tomorrow's rain for three villages. The station in Niphad is slow, and the one in Yeola is broken."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

RAIN = {"lasalgaon": 14, "pimpalgaon": 9, "ozar": 0}  # millimetres expected tomorrow


class RainService(BaseHTTPRequestHandler):
    def do_GET(self):
        village = parse_qs(urlparse(self.path).query).get("village", [""])[0].strip().lower()
        if village == "niphad":
            time.sleep(8)  # an answer that comes far too late
        if village == "yeola":
            self.answer(500, {"error": "sensor database 10.0.3.7 refused the login of rain_admin"})
        elif village in RAIN:
            self.answer(200, {"village": village, "rain_mm": RAIN[village]})
        else:
            self.answer(404, {"error": "no such station"})

    def answer(self, status: int, content: dict):
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(content).encode())
        except OSError:
            pass  # the caller did not wait so long

    def log_message(self, *args):
        pass  # no line in the terminal for each request


def start() -> str:
    """Starts the service in the background and gives back its address."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), RainService)  # port 0: the computer picks one that is free
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/rain"
