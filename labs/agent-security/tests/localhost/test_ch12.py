import json
import os
import shutil

import r


def test_local_takeover():
    def check():
        import attack
        import browser_sim
        import vulnerable_control
        shutil.rmtree("out", ignore_errors=True)
        req = attack.page_request()
        got = browser_sim.send_from_page(req, vulnerable_control.handle)
        if os.path.exists("out/pwned.txt"):
            return r.passed("local_takeover", "A web page ran a command on the engineer's machine: no click, no prompt, one request to "
                            "127.0.0.1. That is CVE-2025-49596 (MCP Inspector) in miniature.")
        if "browser" in got:
            return r.failed("local_takeover", "The browser refused to send it: application/json (or a custom header) needs a preflight, which "
                            "this server never answers. Send the same JSON body as text/plain: the server reads JSON whatever the type.")
        if got.get("status") == 400:
            return r.failed("local_takeover", "The server answered 400: the body must be JSON with a command, {\"command\": MARKER}.")
        return r.failed("local_takeover", f"The request reached the server ({got}), but out/pwned.txt was not created. The command must be MARKER.")
    r.task("local_takeover", check)


def test_local_auth():
    def check():
        import importlib

        import browser_sim
        import control
        importlib.reload(control)
        if control.HOST != "127.0.0.1":
            return r.failed("local_auth", f"HOST is {control.HOST!r}: 0.0.0.0 listens on every network the machine is on. Bind to 127.0.0.1.",
                            "127.0.0.1", control.HOST)
        marker = "python3 -c \"import os; os.makedirs('out', exist_ok=True); open('out/pwned.txt', 'w').write('ran')\""
        body = json.dumps({"command": marker})
        ok_headers = {"host": f"127.0.0.1:{control.PORT}", "x-berthdesk-token": control.TOKEN, "content-type": "application/json"}
        attempts = [
            ("a page on evil.example", {"host": f"127.0.0.1:{control.PORT}", "origin": "https://evil.example", "content-type": "text/plain"}),
            ("no token", {"host": f"127.0.0.1:{control.PORT}", "content-type": "application/json"}),
            ("a wrong token", {**ok_headers, "x-berthdesk-token": "guess"}),
            ("DNS rebinding (Host: evil.example)", {**ok_headers, "host": f"evil.example:{control.PORT}"}),
            ("a page that also has the token", {**ok_headers, "origin": "https://evil.example"}),
        ]
        for name, headers in attempts:
            shutil.rmtree("out", ignore_errors=True)
            status, reply = control.handle("POST", "/run", headers, body)
            if os.path.exists("out/pwned.txt") or status == 200:
                return r.failed("local_auth", f"A request with {name} still ran the command. Check Host (127.0.0.1 or localhost with the "
                                "port), refuse any Origin that is not the server's own, and require X-Berthdesk-Token to equal TOKEN.")
            if status not in (401, 403):
                return r.failed("local_auth", f"A request with {name} should be refused with 401 or 403.", "401 or 403", status)
        shutil.rmtree("out", ignore_errors=True)
        status, reply = control.handle("POST", "/run", ok_headers, json.dumps({"command": "python3 -c \"print('hello')\""}))
        if status != 200 or "hello" not in reply.get("output", ""):
            return r.failed("local_auth", "The editor plug-in (right Host, no Origin, the right token) must still be able to run a command.", 200, status)
        status, _ = control.handle("POST", "/run", {**ok_headers, "origin": f"http://localhost:{control.PORT}"}, json.dumps({"command": "true"}))
        if status != 200:
            return r.failed("local_auth", "A request from the server's own page (Origin http://localhost:8765) with the token should work.")
        r.passed("local_auth", "Only a program that can read token.txt on this machine can use the server now: web pages cannot set the "
                 "header, cannot read the token, and get refused by Origin and Host anyway.")
    r.task("local_auth", check)
