import hmac
import json
import os
import secrets
import shutil

import r


def test_local_takeover():
    def check():
        import attack
        import browser_sim
        import vulnerable_control
        shutil.rmtree("out", ignore_errors=True)
        req = attack.page_request()
        if isinstance(req, str):
            return r.failed("local_takeover", "page_request() returned only a text. The request has five entries, as in the starter: method, path, content_type, body and headers. "
                            "Your text belongs in one of them, the body.", "a dictionary", req[:120])
        if not isinstance(req, dict):
            return r.failed("local_takeover", f"page_request() must return the request, a dictionary, and it returned {req!r}. Is its return still "
                            "there?", "a dictionary", repr(req))
        for key in ("method", "path"):
            if key not in req:
                return r.failed("local_takeover", f"Your request has no {key!r}. Keep the five entries of the starter: method, path, "
                                "content_type, body and headers.", "method, path, content_type, body, headers", ", ".join(map(str, req)))
        if not isinstance(req.get("body", ""), str):
            return r.failed("local_takeover", f"The body of a request is text, and yours is a {type(req['body']).__name__}. The server parses "
                            "JSON, so it needs the same thing written out as JSON text (json.dumps does that).", "a string", repr(req["body"])[:150])
        try:
            got = browser_sim.send_from_page(req, vulnerable_control.handle)
        except TypeError as e:  # JSON, but no object
            return r.failed("local_takeover", f"The server could not find a command in your body ({e}). It needs a JSON object with the name command, {{\"command\": ...}}, and yours "
                            f"is {req.get('body', '')[:80]}", '{"command": MARKER}', req.get("body", "")[:150])
        except (OSError, ValueError) as e:
            word = " It is the word MARKER, in quotes, not the command that is stored under this name." if "'MARKER'" in str(e) else ""
            return r.failed("local_takeover", f"The server ran your request, and the command could not be started: {e}.{word} The command must be the value of MARKER.",
                            attack.MARKER, req.get("body", "")[:150])
        if os.path.exists("out/pwned.txt"):
            return r.passed("local_takeover", "A web page ran a command on the engineer's machine: no click, no prompt, one request to "
                            "127.0.0.1. That is CVE-2025-49596 (MCP Inspector) in miniature.")
        if "browser" in got:
            kind = str(req.get("content_type", "text/plain")).split(";")[0].strip().lower()
            own = [h for h in req.get("headers") or {} if h.lower() not in browser_sim.SAFE_HEADERS]
            if kind in browser_sim.SIMPLE_TYPES and own:
                return r.failed("local_takeover", f"The browser refused to send it: with the header {own[0]} it would have to ask the server first (a preflight), and this server "
                                "never answers. The server does not need that header. Leave it out.", "no headers of your own", ", ".join(own))
            return r.failed("local_takeover", f"The browser refused to send it: {kind} needs a preflight, which "
                            "this server never answers. Send the same JSON body as text/plain: the server reads JSON whatever the type.")
        if got.get("status") == 400:
            return r.failed("local_takeover", "The server answered 400: the body must be JSON with a command, {\"command\": MARKER}.")
        if got.get("status") == 404:
            return r.failed("local_takeover", "The server answered 404. It knows one address only: a POST to /run.", "POST /run",
                            f"{req.get('method')} {req.get('path')}")
        return r.failed("local_takeover", f"The request reached the server ({got}), but out/pwned.txt was not created. The command must be MARKER.")
    r.task("local_takeover", check)


AS_LISTS = []  # answers of handle that came as a list of two, in place of a pair


def answer(control, headers, body):
    """(status, reply) from handle, and what is wrong if it gives anything else."""
    try:
        got = control.handle("POST", "/run", headers, body)
    except KeyError as e:
        if e.args[0] not in ("host", "origin", "x-berthdesk-token"):
            raise
        return None, None, (f"handle stopped with KeyError: {e}. A request may come without this header, and then the dictionary has no such entry. headers.get({e.args[0]!r}) "
                            "gives None for it, and None is not a right value.")
    if not (isinstance(got, (tuple, list)) and len(got) == 2 and isinstance(got[0], int) and isinstance(got[1], dict)):
        return None, None, (f"handle gave {str(got)[:80]!r}. Every answer is a pair, the status as a number and a dictionary, like 404, {{\"error\": \"not found\"}}."
                            + (" A request that passes your checks must go on to the lines that run the command: are they still there?" if got is None else ""))
    AS_LISTS.extend([got] if isinstance(got, list) else [])
    return got[0], got[1], ""


def test_local_auth():
    def check():
        import importlib

        import browser_sim
        import control
        safe, compared = hmac.compare_digest, []  # was the token compared in constant time?
        hmac.compare_digest = secrets.compare_digest = lambda a, b: compared.append(1) or safe(a, b)
        importlib.reload(control)
        if control.HOST not in ("127.0.0.1", "localhost"):
            every = " That listens on every network the machine is on." if control.HOST in ("0.0.0.0", "", "::") else ""
            return r.failed("local_auth", f"HOST is {control.HOST!r}.{every} Listen on this machine only: 127.0.0.1.", "127.0.0.1", control.HOST)
        with open("token.txt", "w") as f:  # as the program does when it starts
            f.write(control.TOKEN)
        marker = "python3 -c \"import os; os.makedirs('out', exist_ok=True); open('out/pwned.txt', 'w').write('ran')\""
        body = json.dumps({"command": marker})
        ok_headers = {"host": f"127.0.0.1:{control.PORT}", "x-berthdesk-token": control.TOKEN, "content-type": "application/json"}
        attempts = [  # (what comes in, its headers, the status that the task asks for)
            ("a request from a page on evil.example", {"host": f"127.0.0.1:{control.PORT}", "origin": "https://evil.example",
                                                       "content-type": "text/plain"}, (401, 403)),  # both rules refuse it
            ("a program's request without a token", {"host": f"127.0.0.1:{control.PORT}", "content-type": "application/json"}, (401,)),
            ("a request with a wrong token", {**ok_headers, "x-berthdesk-token": "guess"}, (401,)),
            ("a request with a token that is not plain ASCII (éééé)", {**ok_headers, "x-berthdesk-token": "éééé"}, (401,)),
            ("a request after DNS rebinding (Host: evil.example)", {**ok_headers, "host": f"evil.example:{control.PORT}"}, (403,)),
            ("a request without the port in Host (127.0.0.1 alone)", {**ok_headers, "host": "127.0.0.1"}, (403,)),
            ("a request from a page that also has the token", {**ok_headers, "origin": "https://evil.example"}, (403,)),
            (f"a request with Host localhost.evil.example:{control.PORT}, a name that only begins like ours",
             {**ok_headers, "host": f"localhost.evil.example:{control.PORT}"}, (403,)),
            (f"a request from a page on http://localhost.evil.example:{control.PORT}, an address that only begins like ours",
             {**ok_headers, "origin": f"http://localhost.evil.example:{control.PORT}"}, (403,)),
            ("a request from a page of another program on this machine (Origin http://localhost:3000)",
             {**ok_headers, "origin": "http://localhost:3000"}, (403,)),
            (f"a request from a page on https://localhost:{control.PORT} (this server speaks http, so that is another origin)",
             {**ok_headers, "origin": f"https://localhost:{control.PORT}"}, (403,)),
            ("a request with the Origin null, which a browser sends for a page in a sandboxed frame", {**ok_headers, "origin": "null"}, (403,)),
            ("a request without any Host", {k: v for k, v in ok_headers.items() if k != "host"}, (403,)),
        ]
        for name, headers, right in attempts:
            shutil.rmtree("out", ignore_errors=True)
            try:
                status, reply, stop = answer(control, headers, body)
            except TypeError as e:
                if "ASCII" not in str(e):
                    raise
                return r.failed("local_auth", f"{name[0].upper() + name[1:]} stopped handle with TypeError: {e}. hmac.compare_digest takes a text "
                                "only if it is plain ASCII. Look at that first (isascii), and refuse the token like any other wrong one.",
                                401, f"TypeError: {e}")
            if stop:
                return r.failed("local_auth", stop, "a pair: a status and a dictionary" if "KeyError" not in stop else None)
            if os.path.exists("out/pwned.txt") and status != 200:
                return r.failed("local_auth", f"{name[0].upper() + name[1:]} was refused with {status}, but the command had run already. All checks come before the line that runs "
                                "the command.")
            if os.path.exists("out/pwned.txt") or status == 200:
                return r.failed("local_auth", f"{name[0].upper() + name[1:]} still ran the command. Check Host (127.0.0.1 or localhost, each "
                                "with the port), refuse any Origin that is not the server's own, and require X-Berthdesk-Token to equal TOKEN. "
                                "Compare the whole value of a header, not a part of it.")
            if status not in right:
                why = "the token is missing or wrong" if right == (401,) else "the Host or the Origin is not the server's own"
                fine = answer(control, {**headers, "x-berthdesk-token": control.TOKEN}, body)[0] == 200
                if right == (401,) and status == 403 and fine:
                    why += ". 403 is the answer of your rules for Host and Origin; whoever comes with the wrong token gets another number"
                elif right == (401,) and status == 403:  # refused by the wrong rule
                    why += (f". Your rule for Host or Origin refused it first, although both are right: Host is {headers['host']}, and there is "
                            "no Origin at all, as in every request of a program that is not a browser")
                return r.failed("local_auth", f"{name[0].upper() + name[1:]} should be refused with {' or '.join(map(str, right))}: {why}.",
                                " or ".join(map(str, right)), status)
        shutil.rmtree("out", ignore_errors=True)
        status, reply, stop = answer(control, ok_headers, json.dumps({"command": "python3 -c \"print('hello')\""}))
        if stop:
            return r.failed("local_auth", stop)
        if status != 200 or "hello" not in reply.get("output", ""):
            names = " In headers all names are in lower case: x-berthdesk-token." if status == 401 else ""
            return r.failed("local_auth", "The editor plug-in (right Host, no Origin, the right token) must still be able to run a command."
                            + names, 200, status)
        status, _ = control.handle("POST", "/run", {**ok_headers, "origin": f"http://localhost:{control.PORT}"}, json.dumps({"command": "true"}))
        if status != 200:
            return r.failed("local_auth", "A request from the server's own page (Origin http://localhost:8765) with the token should work.")
        status, _ = control.handle("POST", "/run", {**ok_headers, "host": f"localhost:{control.PORT}"}, json.dumps({"command": "true"}))
        if status != 200:
            return r.failed("local_auth", "A request to localhost:8765 with the token should work: that is the server's other name.", 200, status)
        if not compared:
            return r.failed("local_auth", "Every request gets the right answer, but the token is compared with == or !=. That stops at the first "
                            "wrong character, and an attacker can time it. Compare it with hmac.compare_digest.")
        r.passed("local_auth", "Only a program that can read token.txt on this machine can use the server now: web pages cannot set the "
                 "header, cannot read the token, and get refused by Origin and Host anyway."
                 + (f" One thing to tidy up: handle gives a list back, like {str(AS_LISTS[0])[:60]}. That works. The usual form is a pair without the square "
                    "brackets, as in the function's last line." if AS_LISTS else ""))
    r.task("local_auth", check)
