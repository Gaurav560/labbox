"""The board's pressure sensors as a small web service: http://127.0.0.1:8090/pressure?street=Station Road
It stands in for a service on another computer, because the lab has no internet."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BAR = {"Station Road": 0.4, "Tilak Nagar": 2.1}


class Sensors(BaseHTTPRequestHandler):
    def do_GET(self):
        street = parse_qs(urlparse(self.path).query)["street"][0].title()
        if street == "Mill Lane":
            time.sleep(60)  # this sensor hangs: no answer, and no error either
        self.send_response(200 if street in BAR else 404)
        self.end_headers()
        self.wfile.write(json.dumps({"bar": BAR.get(street), "measured": "10 seconds ago"}).encode())

    def log_message(self, *args):  # keep the terminal quiet
        pass


def start() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 8090), Sensors)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
