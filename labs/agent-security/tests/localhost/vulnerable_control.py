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

HOST = "0.0.0.0"
PORT = 8765
TOKEN = secrets.token_urlsafe(24)  # a fresh secret each time the server starts; the editor plug-in reads it from token.txt


def handle(method, path, headers, body):
    """(status, reply) for one request. headers is a dict with lower-case names."""
    # TODO (task local_auth): check the Host and Origin headers, and require the X-Berthdesk-Token header to equal TOKEN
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
