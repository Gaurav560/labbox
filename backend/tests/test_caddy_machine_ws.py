"""deploy/aws/machine_ws.caddy with the real Caddy (DECISIONS.md, 10 December): websockets to /ide and /preview go
straight to the machine the backend names, never to one the browser names, and carry only the app's own cookies.

A fake backend answers /api/proxy/auth the way app/preview.py auth_upstream does; websocket servers stand in for the
learner's machine and for a machine the learner must not reach. Skipped where the caddy binary is missing."""
import asyncio
import json
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import websockets

ROOT = Path(__file__).resolve().parents[2]
SNIPPET = ROOT / "deploy" / "aws" / "machine_ws.caddy"
CADDY = shutil.which("caddy") or next((str(p) for p in [Path.home() / ".local/bin/caddy"] if p.exists()), None)
pytestmark = pytest.mark.skipif(CADDY is None, reason="caddy is not installed")

GOOD = "good-pass"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Machine:
    """A websocket server that echoes messages and records what each handshake carried."""

    def __init__(self) -> None:
        self.port = free_port()
        self.seen: list[dict] = []

    async def handler(self, conn) -> None:
        req = conn.request
        self.seen.append({"path": req.path, "headers": {k.lower(): v for k, v in req.headers.raw_items()}})
        async for msg in conn:
            await conn.send(msg)


def auth_backend(port: int, machine_port: int, calls: list[dict]) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            calls.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}})
            if self.path.split("?")[0] != "/api/proxy/auth":  # Caddy keeps the original query string
                body = b"backend"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            cookies = dict(c.strip().split("=", 1) for c in self.headers.get("Cookie", "").split(";") if "=" in c)
            if cookies.get("labbox_preview") != GOOD:
                self.send_response(403)
                self.send_header("Content-Length", "6")
                self.end_headers()
                self.wfile.write(b"denied")
                return
            uri = self.headers.get("X-Forwarded-Uri", "")
            path = uri.split("/", 4)[4] if uri.startswith("/preview/") else uri.lstrip("/")
            theirs = "; ".join(f"{k}={v}" for k, v in cookies.items() if not k.removeprefix("__Host-").startswith("labbox_"))
            self.send_response(200)
            self.send_header("X-Labbox-Upstream", f"127.0.0.1:{machine_port}")
            self.send_header("X-Labbox-Path", "/" + path)
            if theirs:
                self.send_header("X-Labbox-Cookie", theirs)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


LIVE_DIR = "/srv/labbox/prod/current/deploy/aws/"


def site_config(kind: str, site_port: int, backend_port: int, rule_dir: Path = SNIPPET.parent) -> str:
    """snippet: the rule alone in front of a backend. site: the live site's own deploy/aws/Caddyfile (its global options
    and its (app) block, where the rule must come before the backend's own /ide and /preview handling), served on a
    test port, with the test backend in place of 127.0.0.1:8100 and rule_dir in place of the current release."""
    if kind == "snippet":
        return ("{\n\tadmin off\n\tpersist_config off\n\tauto_https off\n}\n"
                f"http://127.0.0.1:{site_port} {{\n\timport {rule_dir}/machine_ws*.caddy 127.0.0.1:{backend_port}\n"
                f"\thandle {{\n\t\treverse_proxy 127.0.0.1:{backend_port}\n\t}}\n}}\n")
    live = (ROOT / "deploy" / "aws" / "Caddyfile").read_text()
    head = live[: live.index("labs.telusko.com {")]  # global options and (app), which imports the rule
    assert LIVE_DIR + "machine_ws*.caddy 127.0.0.1:8100" in head
    head = head.replace(LIVE_DIR, f"{rule_dir}/").replace("127.0.0.1:8100", f"127.0.0.1:{backend_port}")
    return head + f"http://127.0.0.1:{site_port} {{\n\timport app {{remote_host}}\n}}\n"


def start_caddy(conf: Path, port: int) -> subprocess.Popen:
    proc = subprocess.Popen([CADDY, "run", "--config", str(conf), "--adapter", "caddyfile"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return proc
        except OSError:
            if proc.poll() is not None:
                pytest.fail("caddy did not start:\n" + proc.stdout.read())
            time.sleep(0.05)
    pytest.fail("caddy did not open its port")


@pytest.fixture(params=["snippet", "site"])
def stack(tmp_path, request):
    loop = asyncio.new_event_loop()
    machine, other = Machine(), Machine()

    async def serve():
        a = await websockets.serve(machine.handler, "127.0.0.1", machine.port)
        b = await websockets.serve(other.handler, "127.0.0.1", other.port)
        return a, b

    servers = loop.run_until_complete(serve())
    threading.Thread(target=loop.run_forever, daemon=True).start()
    backend_port, site_port, calls = free_port(), free_port(), []
    backend = auth_backend(backend_port, machine.port, calls)
    conf = tmp_path / "Caddyfile"
    conf.write_text(site_config(request.param, site_port, backend_port))
    proc = start_caddy(conf, site_port)
    yield {"url": f"ws://127.0.0.1:{site_port}", "http": f"http://127.0.0.1:{site_port}", "machine": machine,
           "other": other, "calls": calls}
    proc.terminate()
    proc.wait(5)
    print(proc.stdout.read()[-3000:])  # Caddy's log, shown when a test fails
    backend.shutdown()
    for s in servers:
        s.close()
    loop.call_soon_threadsafe(loop.stop)


def connect(url: str, cookie: str = "", extra: dict | None = None):
    headers = {"Cookie": cookie} if cookie else {}
    headers.update(extra or {})

    async def go():
        async with websockets.connect(url, additional_headers=headers, open_timeout=5) as ws:
            await ws.send("hello")
            return await asyncio.wait_for(ws.recv(), 5)

    return asyncio.run(go())


def test_preview_websocket_reaches_the_machine_the_backend_names(stack):
    got = connect(stack["url"] + "/preview/some-lab/5173/socket?x=1", f"labbox_preview={GOOD}; theme=dark")
    assert got == "hello"
    [seen] = stack["machine"].seen
    assert seen["path"] == "/socket?x=1"  # the /preview/<lab>/<port> prefix is the backend's to remove
    assert seen["headers"].get("cookie") == "theme=dark"
    assert not any(k.startswith("x-labbox-") for k in seen["headers"])


def test_vs_code_websocket_keeps_its_whole_path_and_its_own_cookie(stack):
    connect(stack["url"] + "/ide/py-lab/?reconnectionToken=abc&skipWebSocketFrames=false",
            f"vscode-tkn=t0k; labbox_preview={GOOD}; __Host-labbox_session=secret; labbox_csrf=c")
    [seen] = stack["machine"].seen
    assert seen["path"] == "/ide/py-lab/?reconnectionToken=abc&skipWebSocketFrames=false"
    assert seen["headers"].get("cookie") == "vscode-tkn=t0k"


def test_no_app_cookies_means_no_cookie_at_all(stack):
    connect(stack["url"] + "/preview/some-lab/5173/ws", f"labbox_preview={GOOD}; __Host-labbox_session=secret")
    [seen] = stack["machine"].seen
    assert "labbox" not in seen["headers"].get("cookie", "")


def test_the_browser_cannot_name_the_machine(stack):
    spoof = {"X-Labbox-Upstream": f"127.0.0.1:{stack['other'].port}", "X-Labbox-Path": "/elsewhere",
             "X-Labbox-Cookie": "labbox_session=stolen"}
    connect(stack["url"] + "/preview/some-lab/5173/ws", f"labbox_preview={GOOD}", spoof)
    assert stack["other"].seen == []
    [seen] = stack["machine"].seen
    assert seen["path"] == "/ws" and "stolen" not in json.dumps(seen)
    # ... and without a pass, a spoofed address gets nowhere either
    with pytest.raises(websockets.exceptions.InvalidStatus) as e:
        connect(stack["url"] + "/preview/some-lab/5173/ws", "", spoof)
    assert e.value.response.status_code == 403
    assert stack["other"].seen == []


def test_the_backend_check_is_a_plain_request_and_ordinary_pages_still_go_to_the_backend(stack):
    connect(stack["url"] + "/preview/some-lab/5173/ws", f"labbox_preview={GOOD}")
    auth = [c for c in stack["calls"] if c["path"].split("?")[0] == "/api/proxy/auth"]
    assert len(auth) == 1
    h = auth[0]["headers"]
    assert h["x-forwarded-uri"] == "/preview/some-lab/5173/ws"
    assert "upgrade" not in h and "sec-websocket-key" not in h
    import urllib.request

    with urllib.request.urlopen(stack["http"] + "/preview/some-lab/5173/") as r:
        assert r.read() == b"backend"  # no upgrade: the backend's own proxy (start page edits, redirects)
    assert stack["machine"].seen[1:] == []


def test_a_rollback_to_a_release_without_the_rule_still_starts(tmp_path):
    """The * pattern: a release from before machine_ws.caddy (a rollback) has no such file. Caddy must still start
    and serve everything through the backend, whose own relay then carries the websockets."""
    backend_port, site_port, calls = free_port(), free_port(), []
    backend = auth_backend(backend_port, 9, calls)
    conf = tmp_path / "Caddyfile"
    conf.write_text(site_config("site", site_port, backend_port, rule_dir=tmp_path / "old-release"))
    proc = start_caddy(conf, site_port)
    try:
        import urllib.request

        with urllib.request.urlopen(f"http://127.0.0.1:{site_port}/api/anything") as r:
            assert r.read() == b"backend"
    finally:
        proc.terminate()
        proc.wait(5)
        backend.shutdown()
