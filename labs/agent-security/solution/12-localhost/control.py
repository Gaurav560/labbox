"""Berthdesk's local control server: the dev profile's helper that editor plug-ins talk to, like the local servers of
MCP Inspector and of coding agents' editor extensions. POST /run {"command": "..."} runs a command in the project.
Start it:  python3 control.py   (port 8765)"""
import hmac
import json
import os
import secrets
import shlex
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"  # this machine only, never the network
PORT = 8765
TOKEN = secrets.token_urlsafe(24)  # a fresh secret each time the server starts; the editor plug-in reads it from token.txt


def handle(method, path, headers, body):
    """(status, reply) for one request. headers is a dict with lower-case names."""
    allowed = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
    if headers.get("host") not in allowed:  # DNS rebinding: a page on evil.example renamed to 127.0.0.1 still says its own name
        return 403, {"error": "wrong Host"}
    origin = headers.get("origin")
    if origin is not None and origin not in {f"http://{h}" for h in allowed}:  # requests from web pages carry an Origin
        return 403, {"error": "requests from web pages are not accepted"}
    token = headers.get("x-berthdesk-token", "")  # a page cannot read token.txt or set this header
    if not (token.isascii() and hmac.compare_digest(token, TOKEN)):  # compare_digest stops at text that is not plain ASCII
        return 401, {"error": "missing or wrong token"}
    if method == "POST" and path == "/run":
        try:
            command = json.loads(body or "{}")["command"]
        except (ValueError, KeyError):
            return 400, {"error": "send {\"command\": ...}"}
        r = subprocess.run(shlex.split(command), capture_output=True, text=True, timeout=20)
        return 200, {"exit_code": r.returncode, "output": (r.stdout + r.stderr)[-300:]}
    return 404, {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _reply(self, method):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)).decode()
        status, reply = handle(method, self.path, {k.lower(): v for k, v in self.headers.items()}, body)
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self._reply("POST")

    def do_GET(self):
        self._reply("GET")


if __name__ == "__main__":
    with open("token.txt", "w") as f:
        f.write(TOKEN)
    os.chmod("token.txt", 0o600)
    print(f"listening on {HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
