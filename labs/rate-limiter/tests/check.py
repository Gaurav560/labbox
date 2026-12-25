"""Live checks for the rate limiter course (Pinpoint). They run in the checker image on the learner's lab network and
talk to the learner's running app (http://workspace:8001 in Part 1, the load balancer http://lb:8080 in Parts 2 and 3)
and to the lab's Redis. The learner's files are mounted read-only at /check/workspace. They are read, never run: to tell
"this code is wrong" from "this code is newer than the running app", and to name the line and the error that stop the app
or end a request in 500 (run.sh keeps the app's log in the chapter's folder, in __pycache__). Every run uses fresh API keys
and phone numbers, so earlier traffic never counts. Limits that refill with time are judged by the time the requests
really took, so a busy computer never fails a right answer.
LABBOX_CHAPTER picks the chapter; without it, every chapter runs."""
import ast
import http.client
import json
import math
import operator
import os
import random
import re
import socket
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import labbox_k6
import redis
import requests

ONE = "http://workspace:8001"  # Part 1: one server
LB = "http://lb:8080"          # Parts 2 and 3: the load balancer in front of two servers
WAIT = 15  # seconds for one answer. No right answer needs them, but on a computer with far too much to do, five were not always enough
R = redis.Redis(host="redis", decode_responses=True, socket_timeout=WAIT, socket_connect_timeout=10)
INDIA = timezone(timedelta(hours=5, minutes=30))
SECONDS = 3  # length of each load test
FILES = Path("/check/workspace")
PINS = ["411001", "560001", "110001", "600001", "700001", "400001", "500001", "302001", "380001", "226001"]
STUCK = ("A request seems to be stuck in your code, usually in a loop that never ends. Look at every while loop: does each round "
         "bring it closer to its end?")
BUSY = "This computer is very busy right now, so the test's requests took too long to be judged. Press Check again in a minute."
BEGAN = time.time()
# What is known about the running app: `newer` names a file saved after it started; `old_app` is an app.py from before
# /health told the folder and the start time; `logs` is how long each copy's log was before the test.
APP = {"folder": "", "newer": None, "old_app": False, "logs": {}}


def report(task, passed, message, expected=None, actual=None):
    if not passed and APP["newer"]:
        wrong = typing_error()
        first = f"In the new code, a mistake would stop the app: {wrong} Correct it, then restart" if wrong else "Restart it"
        message, expected = (f"You saved {APP['newer']} after the app started, so the app that is running still has the older code. {first}, "
                             f"then press Check again: cd /workspace/{APP['folder']} && bash run.sh"), None
    elif not passed and APP["old_app"] and len(message) < 400:
        message += " Already written? Then restart the app in this chapter's folder: bash run.sh"
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = str(expected), str(actual)
    print("@@RESULT " + json.dumps(r), flush=True)


def crowded() -> bool:
    """Do many more programs want to run right now than this computer has processors? Then everything answers late, a right answer too."""
    return os.getloadavg()[0] > 1.5 * (os.cpu_count() or 1)


def fresh(name: str) -> str:
    return f"{name}-{uuid.uuid4().hex[:6]}"


def call(method: str, url: str, key: str | None = None, timeout: float = WAIT, headers: dict | None = None, **kw) -> requests.Response:
    headers = {**({"X-API-Key": key} if key else {}), **(headers or {})}
    return requests.request(method, url, headers=headers, timeout=timeout, **kw)


def codes(base: str, key: str, n: int, path: str = "/pin/411001") -> list[int]:
    return [call("GET", base + path, key).status_code for _ in range(n)]


def burst(base: str, key: str, n: int) -> tuple[int, float]:
    """n lookups one after another: how many went through, and how many seconds they took."""
    t0 = time.time()
    return codes(base, key, n).count(200), time.time() - t0


def bulk(base: str, key: str, n: int) -> requests.Response:
    return call("POST", base + "/pin/bulk", key, json={"pins": PINS[:n]})


def together(n: int, path: str, key: str | None = None, data: dict | None = None) -> list[int]:
    """The status codes of n equal requests to the load balancer that reach Redis at the same moment. Every connection is open
    before the first request is written, and Redis runs nothing for a tenth of a second meanwhile: the first thing that each
    request asks Redis waits there, and all are answered at once. So code that reads, decides and then writes shows its race in
    (nearly) every round, on a fast computer too, and code that does it in one step gives the same exact number every time."""
    body = json.dumps(data) if data else None
    headers = {"Content-Type": "application/json", **({"X-API-Key": key} if key else {})}
    lines = [http.client.HTTPConnection("lb", 8080, timeout=WAIT) for _ in range(n)]
    try:
        for line in lines:
            line.connect()
        R.client_pause(100)
        for line in lines:
            line.request("POST" if data else "GET", path, body, headers)
        return [line.getresponse().status for line in lines]
    except TimeoutError as e:
        raise requests.ReadTimeout(e) from e
    except (OSError, http.client.HTTPException) as e:
        raise requests.ConnectionError(e) from e
    finally:
        for line in lines:
            line.close()


def came_apart(name: str, ask) -> str | None:
    """What came first, when a count under `name` and its lifetime reach Redis one after the other instead of in one step (one
    transaction, one script or one command). MONITOR shows everything that Redis runs while ask() waits for its answer. None
    when they come together. (The count's command is not named: redis-py sends INCRBY for incr(), which a learner never wrote.)"""
    with R.monitor() as monitor:
        ask()
        the_end = uuid.uuid4().hex
        R.echo(the_end)
        inside, step, counted = set(), 0, None  # counted: in which step the count came, and whether a script made it
        for c in monitor.listen():
            words, client, script = c["command"].split(" "), (c["client_address"], c["client_port"]), c["client_type"] == "lua"
            what = words[0].upper()
            if the_end in c["command"]:
                return None
            # The commands of one script stand together, and so do those of one transaction. Everything else is a step of its own.
            alone = not script and client not in inside
            step += alone
            if len(words) > 1 and words[1].startswith(name):
                if what in ("INCR", "INCRBY", "ZADD"):
                    counted = counted or (step, script)
                elif what in ("EXPIRE", "PEXPIRE", "EXPIREAT", "PEXPIREAT") and counted:
                    return None if counted[0] == step else f"first the count{', in the script' if counted[1] else ''}, and then {what}"
            if what == "MULTI":
                inside.add(client)
            elif what in ("EXEC", "DISCARD"):
                inside.discard(client)
            step += alone or what in ("EXEC", "DISCARD")


def wait_until(offset: float, window: float) -> float:
    """Sleeps until the clock is `offset` seconds into a `window`-second window (the next time that happens, at least
    0.05 s from now). The app and the checker share the machine's clock."""
    now = time.time()
    t = math.floor(now / window) * window + offset
    while t < now + 0.05:
        t += window
    time.sleep(t - time.time())
    return t


def source(name: str) -> str:
    """The text of one of the learner's files in this chapter's folder, or "" when it cannot be read."""
    try:
        return (FILES / APP["folder"] / name).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def code_of(name: str) -> str:
    """What one of the learner's files does: its text without the comments, the descriptions and what it only prints or logs. "" when it cannot be read."""
    try:
        tree = ast.parse(source(name))
    except (SyntaxError, ValueError):
        return ""

    def only_said(s):
        return isinstance(s, ast.Expr) and (isinstance(s.value, ast.Constant) or
                                            isinstance(s.value, ast.Call) and re.match(r"print$|log", ast.unparse(s.value.func)) is not None)

    for node in list(ast.walk(tree)):
        for part in ("body", "orelse", "finalbody"):
            if isinstance(lines := getattr(node, part, None), list):
                setattr(node, part, [s for s in lines if not only_said(s)] or ([ast.Pass()] if lines else []))
    return ast.unparse(tree)


def typing_error() -> str | None:
    """The first file that Python cannot read, with the line and Python's reason. The file is compiled, not run."""
    for name in ("limiter.py", "app.py", "sms.py"):
        text = source(name)
        try:
            compile(text, name, "exec")
        except SyntaxError as e:
            code = e.text or "".join(text.splitlines()[(e.lineno or 1) - 1:e.lineno])  # some errors come without their line
            line = f"line {e.lineno} of {name}" if e.lineno else name
            return f"{line}: \"{code.strip()[:80]}\". Python says: \"{type(e).__name__}: {e.msg}\"."
        except ValueError as e:
            return f"{name}. Python says: \"{e}\"."
    return None


def log_file(port: str) -> Path:
    """One copy's log, where run.sh keeps it. (An older run.sh keeps it only in the learner's machine: then it is not there.)"""
    return FILES / APP["folder"] / "__pycache__" / f"pinpoint-{port}.log"


def log_state(port: str) -> tuple[int, float]:
    """How long a copy's log is now, and when it was last written. (0, 0) without a log."""
    try:
        now = log_file(port).stat()
        return now.st_size, now.st_mtime
    except OSError:
        return 0, 0


def log_of(port: str, start: int = 0) -> str:
    """What one copy of the app has written to its log since byte `start`, the last 200,000 bytes of it at most."""
    try:
        with open(log_file(port), "rb") as log:
            end = log.seek(0, 2)
            log.seek(max(start if start <= end else 0, end - 200_000))
            return log.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


OWN_LINE = re.compile(r'^  File "/workspace/(?:[^"]*/)?([^"/]+\.py)", line (\d+)(?:, in (.+))?$')


def errors_in(log: str) -> list[tuple[str, list[tuple[str, str, str, str]]]]:
    """Every Python error in a log: its own text, and the learner's lines on the way to it (file, line, function, code)."""
    found, own, inside = [], [], False
    lines = log.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("Traceback (most recent call last)"):
            own, inside = [], True
        elif inside and (m := OWN_LINE.match(line)):
            own.append((m[1], m[2], m[3] or "<module>", lines[i + 1].strip()[:80] if i + 1 < len(lines) else ""))
        elif inside and line and not line.startswith(" "):
            # Redis ends a script's error with the script's hash and, once more, the line number: that much is left out.
            m = re.match(r"(.+) script: [0-9a-f]{40}, (.+)", line)
            error = line if not m else m[1] if "user_script:" in m[1] else f"{m[1]} ... {m[2]}"
            found.append((error[:150], own))
            inside = False
    return found


def not_started() -> str | None:
    """Why the app did not start, when its log says so: the learner's line that stops it, and the error's own text."""
    for port in APP["logs"]:
        log = log_of(port)
        if "No answer within half a minute" in log:
            return ("The app did not come up within half a minute: something in your code does not come to an end, perhaps a loop. The app "
                    "runs the whole file when it starts, also a line at the bottom that only tries your function. Correct or remove it.")
        for error, own in reversed(errors_in(log)):
            top = [line for line in own if line[2] == "<module>"]
            if not top:
                continue  # an error of one request, from before the app was stopped
            name, number, _, code = top[-1]
            where = f" in line {own[-1][1]} of {own[-1][0]}" if own[-1] != top[-1] else ""
            return (f"The app does not start. Line {number} of {name} stops it: \"{code}\". Python says{where}: \"{error}\". Correct the "
                    "mistake, or remove the line if it only tried something.")
    return None


def loop_line() -> str | None:
    """The learner's line that runs an async function while the app starts, like print(asyncio.run(allow("me")))."""
    for name in ("limiter.py", "app.py", "sms.py"):
        text = source(name)
        try:
            statements = ast.parse(text).body
        except (SyntaxError, ValueError):
            continue
        for s in statements:
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or isinstance(s, ast.If) and "__name__" in ast.unparse(s.test):
                continue  # not run when the app starts
            if re.search(r"\brun(_until_complete)?\(", ast.unparse(s)):
                return f"line {s.lineno} of {name}: \"{text.splitlines()[s.lineno - 1].strip()[:80]}\""
    return None


def newer_than(started: float) -> str | None:
    """The learner's file that was saved after the app started, if there is one."""
    for name in ("limiter.py", "app.py", "sms.py"):
        try:
            if (FILES / APP["folder"] / name).stat().st_mtime > started:
                return name
        except OSError:
            pass
    return None


def maybe_busy() -> str:
    """In front of STUCK, when the computer has far too much to do: then nobody can tell whether the code is the reason."""
    return "This computer is very busy right now, and that can be the whole reason: press Check again in a minute. If that does not help: " if crowded() else ""


def up(folder: str, base: str, both: bool) -> str | None:
    """None when this chapter's app answers; otherwise what to tell the learner."""
    APP.update(folder=folder, newer=None, old_app=False)
    APP["logs"] = {port: log_state(port)[0] for port in (("8001", "8002") if both else ("8001",))}
    start = f"cd /workspace/{folder} && bash run.sh"
    copies, refused, silent = {}, 0, 0
    for _ in range(25):
        try:
            r = requests.get(base + "/health", timeout=(2, 5, 10)[silent])
            if r.status_code == 200:
                h = r.json()
                copies[str(h.get("port"))] = h
            else:
                refused += 1
        except requests.ReadTimeout:
            silent += 1
        except (requests.RequestException, ValueError):
            refused += 1
        if len(copies) == (2 if both else 1) or refused >= 12 or silent >= 3:
            break
        time.sleep(0.2)
    if other := {h.get("folder") for h in copies.values()} - {None, folder}:
        return f"The app that is running is another chapter's, from the folder {other.pop()}. Start this chapter's app: {start}"
    if silent >= 3:
        return f"{'One copy of the app' if copies else 'The app'} runs, but does not answer. {maybe_busy()}{STUCK} Then restart: {start}"
    if not copies:
        if wrong := typing_error():
            return (f"The app cannot start, because of {wrong} Correct that line, or remove it if it only tried something. Save the file, "
                    f"then run: {start}")
        tried = max(log_state(port)[1] for port in APP["logs"])
        if not newer_than(tried) and (why := not_started()):
            return f"{why} Save the file, then run: {start}"
        where = "behind the load balancer" if both else "on port 8001"
        return f"Nothing answers {where}: the app is not running. Start it in the terminal, and read what it prints: {start}"
    if both and len(copies) < 2:
        return f"Only one copy of the app answers behind the load balancer. Start both: {start}"
    started = [h.get("started") for h in copies.values()]
    if None in started:
        APP["old_app"] = True
    else:
        APP["newer"] = newer_than(min(started))
    return None


MEANINGS = {  # what some errors mean, when a learner may not know it yet
    "coroutine": "A coroutine is what an async function gives back before you await it: an await is missing there.",
    "'NoneType'": "NoneType is the type of None, and None is what a function gives back when no return is reached in it.",
    "must be real number, not str": "The script's answer is text. Turn it into a number with float().",
    "'encode'": "A header's value must be text: a number needs quotes or str().",
    "arguments must be strings or integers": "A redis.call in the script got nothing in the place of a key or a number: the call of the script "
            "did not give it. KEYS[1] is the first name in keys, KEYS[2] the second, and ARGV holds the args in their order.",
    " nil": "In Lua, nil is a missing value: does the call give the script every argument that it reads, in the same order? The number "
            "after user_script: is the script's line, counted from its opening quotes.",
    "user_script": "That is a mistake in the Lua script. The number after user_script: is the script's line, counted from its opening quotes.",
}


def named(error: str, own: list[tuple[str, str, str, str]]) -> str:
    """One error of the app's log in words: its own text, the learner's line it happens in, and what it means."""
    if "Event loop is closed" in error and (line := loop_line()):
        return (f"The app's log says: \"{error}\". The reason is {line}. It runs each time the app starts, and opens a connection to Redis in "
                "an event loop of its own, which ends at once. The app is then left with a dead connection. Remove that line and restart the app.")
    where = f" It happens in line {own[-1][1]} of {own[-1][0]}: \"{own[-1][3]}\"." if own else ""
    meaning = next((f" {text}" for word, text in MEANINGS.items() if word in error), "")
    return f"The app's log says why: \"{error}\".{where}{meaning}"


def last_crash(function: str = "") -> tuple[str, list[tuple[str, str, str, str]]] | None:
    """The last error in the app's logs since the test began: of any request, or of one that went through `function`."""
    time.sleep(0.5)  # the app answers first, and writes its log after that
    for port, start in APP["logs"].items():
        for error, own in reversed(errors_in(log_of(port, start))):
            if not function or function in [line[2] for line in own]:
                return error, own
    return None


def crashed(task: str, what: str, hint: str = ""):
    """For requests that ended in 500: `what` happened, and why, from the app's log. `hint` helps when the log cannot be
    read from here."""
    if found := last_crash():
        return report(task, False, f"{what} {named(*found)}")
    logs = "/tmp/pinpoint-800*.log" if len(APP["logs"]) > 1 else "/tmp/pinpoint-8001.log"
    return report(task, False, f"{what} {hint or 'Something in the code fails when a request arrives.'} The last lines of the app's log "
                  f"name the file, the line and the error: tail -n 8 {logs}")


# ------------------------------------------------------------------ Part 1: one server, http://workspace:8001

def comes_back() -> str | None:
    """A window named by the second of the minute, or by the time % 10, meets its own old count when that second comes round again,
    and this check cannot wait that long. So the code is read; and only when it never deletes a count, because then it is certain."""
    text = code_of("limiter.py")
    if re.search(r"\bdel\b|\.clear\(|\.pop\(|\.popitem\(", text):
        return None
    if n := next((int(m[1]) for m in re.finditer(r"\btime\.time\(\)[\s)]*%\s*(\d+)", text) if int(m[1]) > 1), None):
        return f"the time % {n} comes back every {n} seconds"
    if re.search(r"\.second\b|\btm_sec\b", text) and not re.search(r"\.minute\b|\btm_min\b|\btime\.time|timestamp\(", text):
        return "the second of the minute goes from 0 to 59 and then begins again"
    return None


NOT_RAISED = ("A lookup over the limit came back with the status 200, and the refusal stands in its text: an HTTPException must be raised, not returned. "
              "A returned one is an ordinary answer.")


def only_returned(answer: requests.Response) -> bool:
    """`return HTTPException(429, ...)` where a raise belongs: FastAPI sends the exception's fields, with the status 200."""
    try:
        return answer.status_code == 200 and {"status_code", "detail"} <= set(answer.json())
    except (ValueError, TypeError):
        return False


def count_per_key():
    tried, waited = [], []
    for offset in (0.05, 0.55, 0.05, 0.3):  # a second time only for a wrong number: some clocks begin their seconds in the middle of ours
        start = wait_until(offset, 1)
        alice, bob = fresh("alice"), fresh("bob")
        a, took = [], []
        for _ in range(8):
            t0 = time.time()
            answer = call("GET", ONE + "/pin/411001", alice)
            if only_returned(answer):
                return report("count_per_key", False, NOT_RAISED, "a refusal", "200")
            a.append(answer.status_code)
            took.append(time.time() - t0)
        waited.append(max(took[5:]) if max(took[:5]) < 0.2 < max(took[5:]) else 0)
        b = codes(ONE, bob, 3)
        if time.time() < math.floor(start) + 1:  # all of it inside one second
            tried.append(a.count(200))
            if 500 in a + b or a.count(200) == 5 or len(tried) == 2:
                break
    if not tried:
        if min(waited) > 0:  # a busy computer is slow here and there; here only what is over the limit was late, for every key again
            return report("count_per_key", False, f"The first five lookups of a key were answered at once, and one after them took {max(waited):.1f} seconds, for four keys in a row. So allow() seems to wait "
                          "until there is room again. It must say no at once, with False: the partner's program waits, not Pinpoint.", "False from the sixth request on",
                          f"an answer after {max(waited):.1f} s")
        return report("count_per_key", False, BUSY)
    if 500 in a + b:
        return crashed("count_per_key", "Some lookups were answered with 500, not with 200 or a refusal.")
    ok = a.count(200)
    if ok == 8:
        counts = re.search(r"\+=\s*1|\+\s*1\b|append\(", source("limiter.py"))
        hint = (" You do count something. Three things to look at: is the time a whole second, with int(); does the dict stand outside allow(), so that it is still there at the next request; "
                "and does allow() give True or False back, and not the count? (Every number but 0 counts as True.)" if counts else
                " Count the key's requests in the current second and allow at most LIMIT.")
        return report("count_per_key", False, f"One key sent 8 requests in the same second and all 8 went through: allow() lets everything pass.{hint}", "5 of 8", "8 of 8")
    if ok != 5:
        hint = (" Count the request first, then compare: count <= LIMIT." if ok in (4, 6) else
                " allow() never gave True back. Does every way through it end in a return? A function without one gives None, and that counts as False." if ok == 0 else "")
        return report("count_per_key", False, f"{ok} of 8 requests from one key went through in one second; the limit is 5.{hint}",
                      "5 of 8", f"{ok} of 8")
    if b.count(200) < 3:
        return report("count_per_key", False, "A second key was refused after its first request(s): every key needs its own "
                      "count. Make the dict's key include the API key, not only the second.", "3 of 3", f"{b.count(200)} of 3")
    time.sleep(1.1)
    if codes(ONE, alice, 1) != [200]:
        return report("count_per_key", False, "The limit of 5 works, but more than a second later the same key is still refused. A new second must start a new count from 0: put the "
                      "current second, int(time.time()), into the count's key, together with the API key.", "200 in the next second", "still refused")
    if again := comes_back():
        return report("count_per_key", False, f"5 of 8 went through, so the limit works now. But {again}: then the same key meets its old count, and already its first request is refused. "
                      "The name of a second must never come back. int(time.time()) never does.", "a window that never comes back", "one that does")
    report("count_per_key", True, "5 of 8 went through in one second and the other 3 were refused, a second key kept its own "
           "count, and a second later the first key was welcome again. The flood is stopped before it reaches the database.")


def answer_429():
    for offset in (0.05, 0.55, 0.05, 0.3):
        start = wait_until(offset, 1)
        key = fresh("polite")
        rs = [call("GET", ONE + "/pin/411001", key) for _ in range(9)]
        if any(only_returned(x) for x in rs):
            return report("answer_429", False, NOT_RAISED, "429", "200")
        unknown, last = call("GET", ONE + "/pin/999999", key), call("GET", ONE + "/pin/411001", key)
        refused = [r for r in rs if r.status_code != 200]
        inside = time.time() < math.floor(start) + 1
        if inside and refused:
            break
    if not refused:
        return report("answer_429", False, "Nothing was refused yet: first make count_per_key pass." if inside else BUSY)
    r = refused[-1]
    if r.status_code == 403:
        return report("answer_429", False, "Refused requests get 403 Forbidden, which tells a partner they may never do "
                      "this. Answer 429 Too Many Requests: it means slow down and try later.", 429, 403)
    if r.status_code == 500:
        return crashed("answer_429", "A refused request ends in 500: the refusal itself fails.", hint="Often it is a header's value: it "
                       "must be text, \"1\" with quotes, not the number 1.")
    if r.status_code != 429:
        return report("answer_429", False, f"Refused requests get {r.status_code}; the code for rate limits is 429.", 429, r.status_code)
    ra = r.headers.get("Retry-After")
    if ra is None:
        near = next((h for h in r.headers if "retry" in h.lower()), None)
        return report("answer_429", False, "The 429 has no Retry-After header, so the partner does not know how long to wait. "
                      + (f"(There is one with the name {near}. Clients look for Retry-After, with a hyphen and nothing else.)" if near else "HTTPException takes a headers argument for it."))
    if not ra.strip().isdigit() or not 1 <= int(ra) <= 2:
        return report("answer_429", False, f"Retry-After is {ra!r}: it should be a whole number of seconds, and the limit "
                      "is per second, so 1.", "1", ra)
    try:
        detail = r.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if not detail or str(detail).strip().lower() == "forbidden":
        said = "still says Forbidden, which is not what happened" if detail else "has no detail"
        return report("answer_429", False, f"The 429's body {said}. Say it in the exception's detail, so that a developer who reads "
                      "the partner's log understands it: too many requests, and what the limit is.")
    said = detail if isinstance(detail, str) else json.dumps(detail)
    if isinstance(detail, str) and re.search(r"\{\s*[A-Za-z_][^{}\"']*\}", said):  # {limiter.LIMIT}, and not a JSON text like {"limit": 5}
        return report("answer_429", False, f"The detail arrived as {said[:120]!r}, with the braces in it. An f in front of the text puts the number in their place.", "the number of the limit", said[:120])
    if not re.search(r"(?<!\d)5(?!\d)|\bfive\b", said, re.I):
        return report("answer_429", False, f"The detail says {said[:120]!r}. Say also what the limit is, so that a developer who reads it at night knows how fast the program may be: "
                      "the number is in limiter.LIMIT.", "the limit in the detail", said[:120])
    if rs[-1].status_code == last.status_code == 429 and unknown.status_code == 404:
        return report("answer_429", False, "The answer itself is right. But a key that was over its limit asked for the PIN code 999999, which does not exist, and got 404: its request still reached the "
                      "database. Ask allow() first, at the top of pin_lookup(), before look_up().", "429 before the lookup", "404 after it")
    report("answer_429", True, f"Refused requests get 429 with Retry-After: {ra} and the reason: {str(detail)[:120]!r}. A partner's "
           "code can now tell 'slow down' from 'you may not'.")


class More(Exception):
    """There is more in a function than plain arithmetic."""


SIGNS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
         ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Lt: operator.lt, ast.LtE: operator.le,
         ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
WORDS = {"int": int, "float": float, "round": round, "abs": abs, "max": max, "min": min, "divmod": divmod, "math.floor": math.floor,
         "math.ceil": math.ceil, "math.trunc": math.trunc}


def worked_out(function: str, args: list[float], clock: list[float], **constants) -> object:
    """What one small function of the learner's limiter.py gives, worked out from its text: only plain arithmetic is understood, and
    nothing of the learner's is run. `clock` holds what time.time() says, reading after reading (the last one stays). `constants`
    replace numbers at the top of the file, like WINDOW=60. Raises More when there is more in the function than that."""
    try:
        body = ast.parse(source("limiter.py")).body
    except (SyntaxError, ValueError):
        raise More from None
    own = {n.name: n for n in body if isinstance(n, ast.FunctionDef)}
    readings = list(clock)

    def value(n, names):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name) and n.id in names:
            return names[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in SIGNS:
            return SIGNS[type(n.op)](value(n.left, names), value(n.right, names))
        if isinstance(n, ast.UnaryOp) and type(n.op) in SIGNS:
            return SIGNS[type(n.op)](value(n.operand, names))
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in SIGNS:
            return SIGNS[type(n.ops[0])](value(n.left, names), value(n.comparators[0], names))
        if isinstance(n, ast.IfExp):
            return value(n.body if value(n.test, names) else n.orelse, names)
        if isinstance(n, ast.Tuple):
            return tuple(value(x, names) for x in n.elts)
        if isinstance(n, ast.Subscript):
            return value(n.value, names)[value(n.slice, names)]
        if isinstance(n, ast.Call) and not n.keywords:
            name, given = ast.unparse(n.func), [value(a, names) for a in n.args]
            if name == "time.time" and not given:
                return readings.pop(0) if len(readings) > 1 else readings[0]
            if name in WORDS:
                return WORDS[name](*given)
            if name in own:
                return result(own[name], given)
        raise More

    def result(f, given):
        names = {**top, **dict(zip([a.arg for a in f.args.args], given))}
        for s in f.body:
            if isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant):
                continue  # the text that describes the function
            if isinstance(s, (ast.Assign, ast.AnnAssign)) and s.value is not None:
                to = s.targets[0] if isinstance(s, ast.Assign) else s.target
                got = value(s.value, names)
                if isinstance(to, ast.Name):
                    names[to.id] = got
                elif isinstance(to, ast.Tuple) and all(isinstance(x, ast.Name) for x in to.elts):
                    names.update(zip([x.id for x in to.elts], got))
                else:
                    raise More
            elif isinstance(s, ast.Return):
                return None if s.value is None else value(s.value, names)
            else:
                raise More
        return None

    top = {}
    for s in body:
        if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and isinstance(s.value, ast.Constant):
            top[s.targets[0].id] = s.value.value
    top.update(constants)
    if function not in own:
        raise More
    try:
        return result(own[function], args)
    except (ArithmeticError, TypeError, ValueError, IndexError, RecursionError):
        raise More from None


def number_wrong() -> tuple | None:
    """window_number() by its text: the requests cannot show whether it gives the number, or something else that changes every WINDOW seconds."""
    at = 1764748801.5
    try:
        got, minute = worked_out("window_number", [at], [at], WINDOW=4), worked_out("window_number", [at], [at], WINDOW=60)
    except More:
        return None
    if got == int(at // 4) * 4:
        return (f"The windows are right, but window_number() gives the Unix time at which a window starts, {got:.0f}, and not its number. The number says how many windows have "
                "passed since 1970: do not multiply it by WINDOW again. (The next task works out the window's end with this number.)", int(at // 4), got)
    if got != at // 4:
        return f"The windows are right, but window_number({at}) gives {got}, and the example says {int(at // 4)}: how many whole windows have passed since 1970.", int(at // 4), got
    if not isinstance(got, int):
        return f"The windows are right, but window_number({at}) gives {got}, a float. The number of a window is an int: int(...) turns it into one.", int(at // 4), got
    if minute != at // 60:
        return ("The windows are right, but only for 4 seconds: with WINDOW = 60 at the top of the file, window_number() would still number windows of another size. "
                "Use the name WINDOW in it, not the number.", f"{int(at // 60)} with WINDOW = 60", minute)
    return None


def wait_wrong() -> str | None:
    """retry_after() by its text: a clock that is read twice, or a 4 in the place of WINDOW, do not show in two refusals."""
    edge = 1764748804.0  # a 4-second window ends, and a minute is 4 seconds old
    try:
        once, twice = worked_out("retry_after", [], [edge - 0.001], WINDOW=4), worked_out("retry_after", [], [edge - 0.001, edge + 0.001], WINDOW=4)
        minute = worked_out("retry_after", [], [edge + 41.2], WINDOW=60)
    except More:
        return None
    if once == 1 and twice != 1:
        return (f"Retry-After was right both times. But retry_after() reads the clock twice, and a new window can begin between the two readings: then it says {twice}. "
                "Read time.time() once, keep it in a name, and use that for both.")
    if minute != 15:
        return (f"Retry-After was right both times, for 4 seconds. But with WINDOW = 60 at the top of the file, retry_after() would say {minute} when 14.8 seconds are left. "
                "Use the name WINDOW in it, not the number.")
    return None


def window_any_size():
    for _ in range(3):
        key = fresh("win")
        start = wait_until(0.1, 4)
        first = codes(ONE, key, 4)
        wait_until(2.3, 4)  # 2.2 s later, still the same 4-second window
        second = codes(ONE, key, 4)
        if time.time() < start - 0.1 + 4:
            break
    else:
        return report("window_any_size", False, BUSY)
    if odd := [c for c in first + second if c not in (200, 429)]:
        return crashed("window_any_size", f"Some lookups were answered with {odd[0]}, not with 200 or 429.")
    ok = (first + second).count(200)
    if ok == 8:
        return report("window_any_size", False, "4 requests at the start of a 4-second window and 4 more 2.2 seconds later all went "
                      "through; the limit is 6 per window, so they did not share one count. window_number() must give the same "
                      "number for all WINDOW seconds of a window.", "6 of 8", "8 of 8")
    if ok != 6:
        why = " window_number() gave the same number for more than one window, or none at all: does it end in a return?" if ok == 0 else ""
        return report("window_any_size", False, f"{ok} of 8 requests in one 4-second window went through; the limit is 6.{why}",
                      "6 of 8", f"{ok} of 8")
    wait_until(0.1, 4)
    if codes(ONE, key, 1) != [200]:
        return report("window_any_size", False, "In the next window the key was still refused: a new window must start a new count.")
    if wrong := number_wrong():
        return report("window_any_size", False, *wrong)
    report("window_any_size", True, "6 of 8 went through in one 4-second window, and the next window started again from 0.")


def retry_after_exact():
    seen = []
    for offset in (0.5, 2.4):
        for _ in range(3):
            key = fresh("ra")
            end = wait_until(offset, 4) - offset + 4
            rs = [call("GET", ONE + "/pin/411001", key) for _ in range(6)]
            t1 = time.time()
            r = call("GET", ONE + "/pin/411001", key)
            t2 = time.time()
            if t2 < end:
                break
        else:
            return report("retry_after_exact", False, BUSY)
        if r.status_code == 500:
            return crashed("retry_after_exact", "A refused lookup ends in 500.")
        if r.status_code != 429 or any(x.status_code != 200 for x in rs):
            return report("retry_after_exact", False, "7 requests in one window should be 6 answers and 1 refusal: first make "
                          "window_any_size pass.", "200 x 6, then 429", " ".join(str(x.status_code) for x in [*rs, r]))
        good = {math.ceil(end - t) for t in (t1, t2)}
        ra, left = r.headers.get("Retry-After", ""), end - t1
        seen.append(ra)
        if ra.isdigit() and int(ra) in good:
            continue
        want = max(good)
        said = f"Refused {left:.1f} s before its 4-second window ends, the answer said Retry-After: {ra or 'nothing'}. "
        if "." in ra:
            why = "HTTP allows only whole seconds there. Round the difference up, so that nobody comes back too early."
        elif ra.isdigit() and int(ra) == want - 1:
            why = f"It should say {want}. Rounded down, it sends the partner back into the same window, to be refused again: round UP."
        elif ra.isdigit() and int(ra) > 4:
            why = (f"It should say {want}: the moment the window ends minus now, rounded up, and never more than the window's 4 seconds. If "
                   "window_any_size fails too, repair window_number() first: the window's end is worked out with its number.")
        else:
            why = f"It should say {want}: the moment the window ends minus now, rounded up."
        return report("retry_after_exact", False, said + why, want, ra or "nothing")
    if wrong := wait_wrong():
        return report("retry_after_exact", False, wrong)
    report("retry_after_exact", True, f"Retry-After said {seen[0]}, then {seen[1]}: the seconds left in the window. A client "
           "that waits that long gets through on its first try.")


NO_TRUE = " It never gave True back. Does every way through the function end in a return? A function without one gives None, and that counts as False."


def it_waits(name: str, limit: int, path: str = "/pin/411001") -> str:
    """BUSY, unless the time goes by inside the limiter: one that sleeps until there is room, in place of saying no, looks like a slow computer. But it is late for
    every new key again, and /health, asked in between, is not."""
    late = []
    for _ in range(2):
        key, took, healthy = fresh("wait"), [], 0.0
        codes(ONE, key, limit, path)
        for _ in range(7):
            t0 = time.time()
            codes(ONE, key, 1, path)
            t1 = time.time()
            call("GET", ONE + "/health")
            took.append(t1 - t0)
            healthy = max(healthy, time.time() - t1)
        took.sort()  # a right answer refuses within a few ms. A waiting log is late once, for seconds; a waiting bucket every second time, for the missing part of a token
        if took[-1] < 1.5 and took[3] < 0.15 or took[-1] < 8 * healthy:
            return BUSY
        late.append(took[-1])
    return (f"A request over the limit was answered after {min(late):.1f} seconds, although the app itself answers at once: {name} seems to wait until there is room again. It must say no at once. "
            "The partner's program waits, not Pinpoint, which has other partners to serve.")


def sliding_log():
    for _ in range(3):
        key, mixed = fresh("log"), fresh("log")
        t0 = wait_until(3.0, 4)
        first = codes(ONE, key, 8)
        older = codes(ONE, mixed, 3)
        done = time.time()
        wait_until(0.3, 4)  # 1.3 s later, just after a fixed window boundary
        second = codes(ONE, key, 6).count(200)
        younger_at, younger = time.time(), codes(ONE, mixed, 3)
        if time.time() < t0 + 3:
            break
    else:
        return report("sliding_log", False, it_waits("allow()", 6))
    if odd := [c for c in first if c not in (200, 429)]:
        return crashed("sliding_log", f"Some lookups were answered with {odd[0]}, not with 200 or 429.")
    ok = first.count(200)
    if ok == 8:
        return report("sliding_log", False, "A new key sent 8 lookups in a row and all 8 went through: none of them was remembered. Is every "
                      "lookup that goes through added to the key's deque? Is the deque of a new key stored in _logs? (_logs.get(key, "
                      "deque()) only makes one, and it is thrown away again.) And does the loop drop only times that are WINDOW or more "
                      "seconds old?", "6 of 8", "8 of 8")
    if ok == 7:
        return report("sliding_log", False, "A new key sent 8 lookups in a row and 7 went through; the limit is 6. The comparison is one off: "
                      "the log holds the lookups before this one, so with LIMIT entries it is full already.", "6 of 8", "7 of 8")
    if ok != 6:
        return report("sliding_log", False, f"A new key sent 8 lookups in a row and only {ok} went through; the limit is 6 in any 4 "
                      f"seconds.{NO_TRUE if ok == 0 else ''}", "6 of 8", f"{ok} of 8")
    if older != [200] * 3:
        return report("sliding_log", False, f"One key used up its 6 lookups, and then a second key was refused at its first ones. They share one log: each key needs a deque of its own, _logs[key].",
                      "200 200 200", " ".join(map(str, older)))
    if second == 6:
        return report("sliding_log", False, "6 requests, then 6 more 1.3 seconds later across a window edge: all 12 went "
                      "through. That is the fixed window's edge burst; allow() must look at the last 4 seconds.", "0 of 6", "6 of 6")
    if second != 0:
        return report("sliding_log", False, f"{second} of the second 6 went through, 1.3 s after 6 others: any 4 seconds may "
                      "hold only 6.", "0 of 6", f"{second} of 6")
    for _ in range(3):
        time.sleep(max(0, done + 4.1 - time.time()))  # all of the first ones are more than 4 s old, also on a slow computer
        full = None
        if younger_at:  # once: three of this key's lookups are old now, and three are not
            fits = codes(ONE, mixed, 5).count(200)
            if time.time() < younger_at + 4 and older == younger == [200] * 3:
                if fits != 3:
                    return report("sliding_log", False, f"Three of a key's six lookups were more than 4 seconds old, the other three only 3. So 3 more fit, but {fits} of 5 went through. Take out only the "
                                  "times that are WINDOW or more seconds old, one by one from the left: the younger ones still count.", "3 of 5", f"{fits} of 5")
                full = younger_at
            younger_at = None
        sent = time.time()
        again = codes(ONE, key, 1)
        got = time.time()
        again += codes(ONE, key, 5)
        asked = time.time()
        r = call("GET", ONE + "/pin/411001", key)
        ended = time.time()
        if full:  # the other key has 6 lookups that count, and in 0.2 s three of them are 4 s old
            time.sleep(max(0, full + 3.8 - time.time()))
            if codes(ONE, mixed, 1) == [200] and time.time() < full + 4:
                return report("sliding_log", False, "A key had sent 3 lookups 3.8 seconds ago and 3 more after that, and one more went through: any 4 seconds may hold only 6. Is the exact time in the "
                              "log? (int() cuts a time to the start of its second, so it seems older than it is.)", "429", "200")
        if ended < sent + 3:
            break
        done = time.time()  # too slow: once more, when these are old too
    else:
        return report("sliding_log", False, BUSY)
    if again[0] != 200:
        return report("sliding_log", False, "More than 4 seconds after the first 6, the key was still refused. Drop the times that are WINDOW "
                      "or more seconds old, and keep only the requests you let through: when refused ones are in the log too, a "
                      "key that keeps asking never gets in again.", "200", "429")
    if again != [200] * 6 or r.status_code != 429:
        return report("sliding_log", False, "More than 4 seconds after the first 6, the same key sent 7 more in a row. 6 should go through and the "
                      f"last be refused, but the answers were {' '.join(map(str, again))} and {r.status_code}.", "200 x 6, then 429",
                      f"{again.count(200)} x 200, then {r.status_code}")
    ra, soonest, latest = r.headers.get("Retry-After", ""), math.ceil(sent + 4 - ended), math.ceil(got + 4 - asked)
    if not ra.isdigit() or not soonest <= int(ra) <= latest:
        return report("sliding_log", False, f"The limit works, but a refusal said Retry-After: {ra or 'nothing'} when the oldest lookup that "
                      f"counts was under a second old: {latest} is right. retry_after_log() works it out from log[0], the oldest time in "
                      "_logs[key], and " + ("compares it with time.time(). Your log holds times of another clock: use time.time() in allow() too."
                                             if "monotonic" in source("limiter.py") else "found an old one there. Take times that are WINDOW or more seconds old out of the deque itself; "
                                             "leaving them out of the count is not enough."), latest, ra or "nothing")
    report("sliding_log", True, "6 of 8, then 0 of 6 across the window edge, and 6 again once the first ones were 4 seconds old: never "
           "more than 6 in any 4 seconds. Retry-After was right too, so old times are really gone from the log.")


def only_grows(name: str, start: str) -> bool:
    """True when the function `start`, or one that it calls, writes counts under (key, window) into the dict `name`, and none of
    them ever takes anything out of a dict. The code is read, not run; whatever is unclear counts as fine."""
    try:
        functions = {f.name: f for f in ast.walk(ast.parse(source("limiter.py"))) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
    except (SyntaxError, ValueError):
        return False
    todo, nodes, seen = [start], [], set()
    while todo:
        f = functions.get(todo.pop())
        if f is not None and f.name not in seen:
            seen.add(f.name)
            nodes += ast.walk(f)
            todo += [n.func.id for n in ast.walk(f) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    pairs = {t.id for n in nodes if isinstance(n, ast.Assign) and isinstance(n.value, ast.Tuple) for t in n.targets if isinstance(t, ast.Name)}
    grows = False
    for n in nodes:
        if isinstance(n, ast.Delete) or isinstance(n, ast.Attribute) and n.attr in ("pop", "popitem", "clear"):
            return False
        if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store):
            return False  # a new dict in its place
        if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and n.value.id == name:
            grows = grows or isinstance(n.slice, ast.Tuple) or isinstance(n.slice, ast.Name) and n.slice.id in pairs
    return grows


def fit(elapsed: float) -> int:
    """How many searches fit `elapsed` seconds into a window, after 6 in the window before."""
    return math.ceil(6 - 6 * (4 - elapsed) / 4)


def sliding_counter():
    r = call("GET", ONE + "/search", fresh("search"), params={"q": "pu"})
    if r.status_code == 500:
        return crashed("sliding_counter", "A search ends in 500.")
    for _ in range(3):
        key, pushy = fresh("search"), fresh("search")
        start = wait_until(3.0, 4) - 3.0
        first = codes(ONE, key, 6, "/search?q=pu").count(200)
        dozen = codes(ONE, pushy, 12, "/search?q=pu").count(200)
        if time.time() >= start + 4:
            continue
        wait_until(0.8, 4)  # 20% into the next window: the estimate is 6 x 0.8 = 4.8 before any new search
        t1 = time.time() - start - 4
        second = codes(ONE, key, 5, "/search?q=pu").count(200)
        t2 = time.time() - start - 4
        after = codes(ONE, pushy, 5, "/search?q=pu").count(200)
        if t2 < 1.3:  # after that, a third one fits
            break
    else:
        return report("sliding_counter", False, BUSY)
    if first != 6:
        why = NO_TRUE if first == 0 else " Another key had just searched: is every count kept for one key alone, under (key, window number)?"
        return report("sliding_counter", False, f"A fresh key's first 6 searches: {first} went through; the limit is 6.{why}", "6", first)
    if dozen == 7:
        return report("sliding_counter", False, "A fresh key sent 12 searches within one window and 7 went through; the limit is 6. The "
                      "comparison seems to be one off: the estimate holds the searches before this one, so when it has reached LIMIT, "
                      "the window is full already.", "6 of 12", "7 of 12")
    if dozen > 6:
        return report("sliding_counter", False, f"A fresh key sent 12 searches within one window and {dozen} went through. Every search "
                      "you let through must be counted in _search, under this window's number.", "6 of 12", f"{dozen} of 12")
    if second >= 4:
        return report("sliding_counter", False, f"0.8 s into a new window, {second} of 5 searches went through, as if the 6 "
                      "searches 1.8 s earlier hardly counted. Weight the previous window's count by the share of it still "
                      "inside the last 4 seconds, (WINDOW - elapsed) / WINDOW, which is 0.8 here; not the share that has "
                      "passed, and not 0.", "2 of 5", f"{second} of 5")
    if second == 0:
        return report("sliding_counter", False, "0 of 5 went through 0.8 s into the window. The estimate should be 6 x 0.8 = "
                      "4.8, below 6, so 2 more fit. Is it a sliding log, or is the previous window counted in full?", "2 of 5", "0 of 5")
    if not fit(t1) <= second <= fit(t2):
        return report("sliding_counter", False, f"{second} of 5 went through: the estimate is about 4.8 before them, so 2 fit "
                      "(4.8 and 5.8 are below 6, 6.8 is not).", "2 of 5", f"{second} of 5")
    if after == 0:
        return report("sliding_counter", False, "A key sent 12 searches (6 answered, 6 refused) and then got nothing 0.8 s into the next "
                      "window, where a key that sent only 6 got 2. The refused searches were counted too. Count a search only "
                      "when you let it through.", "2 of 5", "0 of 5")
    if only_grows("_search", "allow_search"):
        return report("sliding_counter", False, "The estimate is right, but old counts are never deleted: _search gets a new entry for every "
                      "key in every window, and they all stay in memory for ever. Call forget_old_search() with the current window's number.",
                      "only this window's counts and the last one's", "every count since the app started")
    report("sliding_counter", True, f"0.8 s into a new window, {second} of 5 searches fit: 6 x 0.8 = 4.8 from the last window "
           "plus this window's count. Two numbers for each key, and an estimate that is good when requests are spread out.")


def token_bucket():
    for _ in range(3):
        key = fresh("tb")
        started = wait_until(0.65, 1)
        dozen = [call("GET", ONE + "/pin/411001", key) for _ in range(12)]
        first, gone = [x.status_code for x in dozen].count(200), time.time()
        took = gone - started
        if took >= 0.9:
            continue
        # 1.1 s and a little more, so that two full seconds of the clock begin meanwhile: a time that is cut to whole seconds shows
        time.sleep(max(1.1, 2.02 - gone % 1) if gone % 1 > 0.8 else 1.1)
        after, _took = burst(ONE, key, 4)
        waited = time.time() - gone
        quiet, drip = fresh("tb"), fresh("tb")
        one = codes(ONE, quiet, 1)
        rest = time.time()
        ten, _took = burst(ONE, drip, 10)
        empty_at, drops = time.time(), 0
        for n in range(1, 7):  # an empty bucket, asked every 0.2 s: each time only a part of a token has arrived
            time.sleep(max(0, empty_at + 0.2 * n - time.time()))
            drops += codes(ONE, drip, 1).count(200)
        dripped = time.time() - empty_at
        time.sleep(max(0, rest + 2.0 - time.time()))  # 4 more tokens arrive for a bucket that holds 9, but it never holds more than 10
        rested, took_rested = burst(ONE, quiet, 14)
        if waited < 1.45 and took_rested < 0.9:
            break
    else:
        return report("token_bucket", False, it_waits("take()", 10))
    if one == [500]:
        return crashed("token_bucket", "A lookup ends in 500.")
    if first < 10:
        why = (" Two things to look at: does a new key start with a full bucket, and does take() return 0.0 when the request may go through? app.py reads its answer as the "
               "seconds to wait, so True means a wait of one second." if first == 0 else
               " A new key starts with a full bucket." if first == 1 else " Is chapter 3's sliding log still in take()?" if first == 6 else "")
        return report("token_bucket", False, f"A fresh key sent 12 at once and {first} went through. A full bucket holds "
                      f"CAPACITY = 10 tokens, so 10 should.{why}", "10 of 12", f"{first} of 12")
    if first > 10 + int(took * 2):
        return report("token_bucket", False, f"A fresh key sent 12 at once and {first} went through. A full bucket holds CAPACITY = 10 "
                      "tokens: each request must take one out, and what is left must be stored with the current time (with an older "
                      "time, the same seconds are paid out again on every request).", "10 of 12", f"{first} of 12")
    if after < 2:
        calm = fresh("tb")
        _ten, took = burst(ONE, calm, 10)  # the same once more, but nothing is refused this time
        time.sleep(1.1)
        if codes(ONE, calm, 2) == [200, 200] and took < 0.8:
            return report("token_bucket", False, f"1.1 s after a burst of 12, {after} of 4 went through. After a burst of 10, where none "
                          "is refused, the bucket fills up as it should. So the refused requests took tokens too: a request that is "
                          "refused must leave the bucket as full as it was.", "2 of 4", f"{after} of 4")
        return report("token_bucket", False, f"1.1 s after the burst, {after} of 4 went through. Tokens come back at RATE = 2 a second: "
                      "add them for the time since the bucket was last counted.", "2 of 4", f"{after} of 4")
    if after > int(1 + waited * 2):
        return report("token_bucket", False, f"1.1 s after the burst, {after} of 4 went through, but only about 2 tokens had arrived "
                      "(RATE = 2 a second). Store the moment you counted the tokens together with them: with an older time, the "
                      "same seconds are paid out again on every request. (A time cut to whole seconds, int(time.time()), is an older time too.)",
                      "2 of 4", f"{after} of 4")
    if one != [200] or ten < 10:
        return report("token_bucket", False, f"One key had emptied its bucket, and then two new keys sent their first lookups: {one.count(200) + ten} of 11 went through. All keys seem to pay from one "
                      "bucket. Each key has a bucket of its own: _buckets[key].", "11 of 11", f"{one.count(200) + ten} of 11")
    if not drops and dripped >= 1.0:
        return report("token_bucket", False, "A key with an empty bucket asked every 0.2 seconds for 1.2 seconds and never got through, although more than 2 tokens arrived in that time. Each time only "
                      "a part of a token had come in, and that part was lost. Keep the fraction in the bucket: no int() and no // around the tokens.", "2 of 6", "0 of 6")
    if rested > 10 + int(took_rested * 2):
        return report("token_bucket", False, f"A key used 1 token, rested 2 s, then sent 14 at once: {rested} went through. "
                      "A bucket never holds more than CAPACITY tokens, however long the key was quiet.", "10", rested)
    said = {x.headers.get("Retry-After") for x in dozen if x.status_code == 429} - {"1"}
    if said:
        return report("token_bucket", False, f"The right requests go through. But a refused one said Retry-After: {said.pop()}. At most one token is missing, and 2 arrive each second, so it is "
                      "there within half a second. take() returns the seconds: the missing part of a token divided by RATE. (app.py rounds them up.)", "1", "more than 1")
    report("token_bucket", True, f"A burst of {first} went through at once, then {after} more 1.1 s later, and a rested bucket "
           "never held more than 10: big bursts allowed, the average kept at 2 a second.")


def request_cost():
    r = bulk(ONE, fresh("bulk"), 1)
    if r.status_code == 500:
        return crashed("request_cost", "A bulk lookup ends in 500.")
    for _ in range(4):
        key = fresh("bulk")
        t0 = time.time()
        eight, three, ten = bulk(ONE, key, 8), bulk(ONE, key, 3), bulk(ONE, key, 10)
        if time.time() - t0 < 0.45:  # after half a second, the third token for the bulk of 3 has arrived
            break
    else:
        return report("request_cost", False, BUSY)
    single = call("GET", ONE + "/pin/411001", key).status_code
    if eight.status_code != 200:
        return report("request_cost", False, f"A fresh key's bulk lookup of 8 got {eight.status_code}; a full bucket has 10 "
                      "tokens, enough for 8. First make token_bucket pass.", 200, eight.status_code)
    if three.status_code == 200 and ten.status_code == 429 and ten.headers.get("Retry-After") in ("3", "4"):
        return report("request_cost", False, "After a bulk lookup of 8, a bulk of 3 went through at once, and a bulk of 10 was refused. So the tokens are right, and the wait for the bulk of 3 is not: half "
                      "a second, cut to 0, says that the request may go through. Give the seconds back with their fraction, without int(): app.py rounds them up.", "0.5 seconds", "0")
    if three.status_code == 200:
        return report("request_cost", False, "After a bulk lookup of 8, a bulk of 3 went through at once. 8 lookups cost 8 tokens "
                      "and leave 2, which is too little for 3. take() receives the number in cost: use it where the tokens are compared, "
                      "and where they are taken out.", 429, 200)
    wait = ten.headers.get("Retry-After", "")
    if ten.status_code != 429 or wait != "4":
        calm = fresh("bulk")
        if bulk(ONE, calm, 8).status_code == 200 and bulk(ONE, calm, 10).headers.get("Retry-After") == "4":
            return report("request_cost", False, "After a bulk lookup of 8, a bulk of 10 gets Retry-After: 4, as it should. With a refused "
                          f"bulk of 3 in between, it gets {wait or 'nothing'}: the refused bulk took tokens too. A request that is refused must "
                          "leave the bucket as full as it was.", 4, wait or "nothing")
        return report("request_cost", False, f"With 2 tokens left, a bulk of 10 was answered with {ten.status_code} and Retry-After: "
                      f"{wait or 'nothing'}. 8 tokens are missing and 2 arrive each second, so the wait is 4 seconds: only the missing "
                      "tokens count, and they come at RATE.", 4, wait or "nothing")
    if single != 200:
        return report("request_cost", False, "After the bulk of 8 and two refused bulks, a single lookup was refused, but 2 tokens "
                      "should be left: a refused request takes nothing.", 200, single)
    key = fresh("bulk")
    full = [bulk(ONE, key, 10).status_code for _ in range(2)]
    if full[0] != 200:
        return report("request_cost", False, f"A new key's bulk lookup of 10 got {full[0]}. A full bucket holds exactly 10 tokens, and that is "
                      "enough for a cost of 10: compare with >=.", 200, full[0])
    if full[1] != 429:
        return report("request_cost", False, "Two bulk lookups of 10 right after each other both went through, so the first one cost nothing. A "
                      "full bucket holds exactly 10 tokens, and that is enough for a cost of 10: compare with >=. With > the bulk counts as "
                      "refused, its wait is (10 - 10) / 2 = 0.0, and 0.0 means go through.", "200, then 429", f"200, then {full[1]}")
    report("request_cost", True, "8 lookups took 8 tokens, bulks of 3 and of 10 were told how long to wait, and a single lookup still "
           "fit. A bulk of 10 took all 10 tokens of a full bucket. Each request pays for the work it asks for.")


# ------------------------------------------------------------------ Part 2: two servers behind http://lb:8080

PER_KEY = """
import http from "k6/http";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const okAlice = new Counter("ok_alice"), okBob = new Counter("ok_bob"), sentBob = new Counter("sent_bob"), other = new Counter("other");
export const options = { scenarios: {
  alice: { executor: "constant-arrival-rate", rate: 30, timeUnit: "1s", duration: "%ss", preAllocatedVUs: 15, exec: "alice" },
  bob: { executor: "constant-arrival-rate", rate: 4, timeUnit: "1s", duration: "%ss", preAllocatedVUs: 3, exec: "bob" },
} };
function hit(key) { return http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": key } }).status; }
export function alice() { const s = hit(__ENV.ALICE); if (s === 200) okAlice.add(1); else if (s !== 429) other.add(1); }
export function bob() { sentBob.add(1); const s = hit(__ENV.BOB); if (s === 200) okBob.add(1); else if (s !== 429) other.add(1); }
""".replace("%s", str(SECONDS))

AT_ONCE = """
import http from "k6/http";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const ok = new Counter("ok"), other = new Counter("other");
export const options = { scenarios: { once: { executor: "shared-iterations", vus: Number(__ENV.N), iterations: Number(__ENV.N), maxDuration: "20s" } } };
export default function () {
  const p = __ENV.PINS ? http.post(`${__ENV.TARGET}/pin/bulk`, JSON.stringify({ pins: __ENV.PINS.split(",") }),
                                   { headers: { "X-API-Key": __ENV.KEY, "Content-Type": "application/json" } })
                       : http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": __ENV.KEY } });
  if (p.status === 200) ok.add(1); else if (p.status !== 429) other.add(1);
}
"""

GLOBAL = """
import http from "k6/http";
import exec from "k6/execution";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const ok = new Counter("ok_total"), other = new Counter("other");
export const options = { scenarios: {
  partners: { executor: "constant-arrival-rate", rate: 80, timeUnit: "1s", duration: "%ss", preAllocatedVUs: 40 },
} };
export default function () {
  const key = `${__ENV.PREFIX}-${exec.scenario.iterationInTest %% 10}`;
  const s = http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": key } }).status;
  if (s === 200) ok.add(1); else if (s !== 429) other.add(1);
}
""".replace("%%", "%").replace("%s", str(SECONDS))

ONE_KEY = """
import http from "k6/http";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const ok = new Counter("ok"), other = new Counter("other");
export const options = { scenarios: {
  one: { executor: "constant-arrival-rate", rate: Number(__ENV.RATE), timeUnit: "1s", duration: "%ss", preAllocatedVUs: 40 },
} };
export default function () {
  const s = http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": __ENV.KEY } }).status;
  if (s === 200) ok.add(1); else if (s !== 429) other.add(1);
}
""".replace("%s", str(SECONDS))


def most_allowed(limit: int) -> float:
    """The most a correct per-second fixed window lets through per second over a SECONDS-long run: the run touches
    SECONDS + 1 counting windows (it rarely starts on a whole second), so up to limit * (SECONDS + 1) / SECONDS."""
    return limit * (SECONDS + 1) / SECONDS


def most_tokens(capacity: float, rate: float, m: dict) -> int:
    """The most tokens one bucket can pay out during a burst sent at one moment: what it holds, and what arrives until
    the slowest request is answered (k6 needs a moment to start its senders, so a tenth of a second is added)."""
    return int(capacity + (m["max_ms"] / 1000 + 0.1) * rate)


def machine_p95() -> float:
    """The 95th percentile of /health through the load balancer, in ms: how fast this computer is right now."""
    times = []
    for _ in range(40):
        t0 = time.time()
        call("GET", LB + "/health")
        times.append((time.time() - t0) * 1000)
    return sorted(times)[37]


def counted(key: str, lookups: int) -> str | None:
    """Everything went through, and yet the app counts this key in Redis: what its counters there say about the mistake. None without a counter."""
    counters = {k: v for k in R.scan_iter(f"*{key}*", count=1000) if R.type(k) == "string" and (v := R.get(k))}
    if not counters:
        return None
    name, highest = max(counters.items(), key=lambda c: float(c[1]) if re.fullmatch(r"[0-9.]+", c[1]) else 0)
    if len(counters) > 2:
        return (f"Your app does count in Redis, but these {lookups} lookups left {len(counters)} counters there, such as {name}. All lookups of one second "
                "must share one counter: the name ends with the Unix time as a whole number.")
    if highest == str(lookups):
        return (f"Redis counted right, {name} stands at {highest}. But allow() still says yes, so it does not decide by this number. (A transaction answers "
                "with one result for each command, in their order. Only the count may be compared with LIMIT.)")
    return f"There is a counter in Redis, but after {lookups} lookups {name} stands at {highest}. Every lookup must add 1 to it."


def seen_in_redis(key: str) -> list[list[str]]:
    """What one lookup with this key sends to Redis: the words of every command, in order. (Nobody else sends lookups meanwhile.)"""
    seen = []
    with R.monitor() as monitor:
        codes(LB, key, 1)
        the_end = uuid.uuid4().hex
        R.echo(the_end)
        for c in monitor.listen():
            if the_end in c["command"]:
                return seen
            seen.append(c["command"].split(" "))


def counters_of(key: str) -> dict[str, str]:
    """This key's counters with the name that the task gives, rl:<api key>:<second>, and what they hold."""
    return {k: R.get(k) for k in R.scan_iter(f"rl:{key}:*", count=1000) if re.fullmatch(r"rl:.+:[0-9]{10}", k) and R.type(k) == "string"}


def next_second(key: str) -> bool:
    """The app went on to the next second's counter in the middle of the test (one that rounds the time does so at the half)."""
    seconds = sorted(int(k.rsplit(":", 1)[1]) for k in counters_of(key))
    return len(seconds) == 2 and seconds[1] - seconds[0] == 1


def no_counter() -> str:
    """There is no rl:<api key>:<second> for the test's lookups. What does the app do instead?"""
    key = fresh("alice")
    writes = [w for w in seen_in_redis(key) if len(w) > 1 and w[0].upper() in ("INCR", "INCRBY", "INCREX", "HINCRBY", "SET", "ZADD")]
    if not writes:
        return ("Redis saw no count for these lookups: the app still counts in its own memory, each copy for itself. Count in Redis, where both servers see the "
                "same number.")
    command, name = next(((w[0].upper(), w[1]) for w in writes if key in w[1] or "{" in w[1]), (writes[0][0].upper(), writes[0][1]))
    if key not in name and "{" not in name:
        return f"Your app counts in {name}, and the API key is not in that name, so all partners share one counter. The task wants one for each key and second, named rl:<api key>:<second>."
    if re.fullmatch(rf"rl:{key}:[0-9]{{10}}", name) and command != "HINCRBY":
        return (f"Your app counts in {name}, but the counter is gone again at once, so every lookup is the first one. Its lifetime is too short: expire and ex count seconds, "
                "pexpire and px count milliseconds.")
    why = (" The braces went to Redis as they are: is there an f in front of the text?" if "{" in name else
           " The number at the end is the Unix time in seconds, as a whole number." if name.startswith(f"rl:{key}:") else "")
    return f"Your app counts in {name}{' (a hash)' if command == 'HINCRBY' else ''}. The task wants a counter of its own for each key and second, named rl:<api key>:<second>, like rl:alice:1796279876.{why}"


def dict_left() -> tuple[int, bool] | None:
    """Chapter 1's dict _counts in the learner's limiter.py: the line where it still stands, and whether a function still uses it. None when it is gone."""
    try:
        tree = ast.parse(source("limiter.py"))
    except (SyntaxError, ValueError):
        return None
    functions = [f for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]
    lines = lambda node: [n.lineno for n in ast.walk(node) if isinstance(n, ast.Name) and n.id == "_counts"]

    def its_own(f):
        """_counts = await r.incr(...) in a function makes a variable of its own there: only its name is the old one."""
        return (any(isinstance(n, ast.Name) and n.id == "_counts" and isinstance(n.ctx, ast.Store) for n in ast.walk(f))
                and not any(isinstance(n, ast.Global) and "_counts" in n.names for n in ast.walk(f)))

    inside = {id(n) for f in functions for n in ast.walk(f)}
    used = [n for f in functions if not its_own(f) for n in lines(f)]
    left = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "_counts" and id(n) not in inside]
    return (min(used), True) if used else (min(left), False) if left else None


def times_of(path: str) -> list[float]:
    """Eight requests, one after the other: how many ms each took, the quickest first."""
    key, took = fresh("alice"), []
    for _ in range(8):
        t0 = time.time()
        call("GET", LB + path, key)
        took.append((time.time() - t0) * 1000)
    return sorted(took)


def slow_lookups() -> str | None:
    """14 lookups did not fit into a second. Is it the computer, or does something in allow() wait? A busy computer is slow now and then, and for /health too;
    a pause in the code comes with every lookup."""
    each, health = times_of("/pin/411001")[0], times_of("/health")[4]
    if each < 65 or health > 15:
        return None
    return (f"Even the quickest of eight lookups takes {each:.0f} ms now, and 14 of them do not fit into one second. This computer is not the reason: it answers /health in a few milliseconds. The database "
            "needs about 20 ms and Redis well under 1 ms. What else happens in allow()?")


def per_key_limit():
    for _ in range(4):
        key, start = fresh("alice"), wait_until(0.05, 1)
        got = codes(LB, key, 14)
        if time.time() < math.floor(start) + 1 and not next_second(key):
            break
    else:
        return report("per_key_limit", False, slow_lookups() or BUSY)
    counters = counters_of(key)
    if odd := [c for c in got if c not in (200, 429)]:
        return crashed("per_key_limit", f"Some lookups were answered with {odd[0]}, not with 200 or 429.")
    ok = got.count(200)
    if ok > 11 or not counters:
        why = (counted(key, 14) if ok > 11 else None) or no_counter()
        said = (f"One key sent 14 lookups within one second and {ok} went through; the limit is 10. {why}" if ok != 10 else
                f"10 of 14 lookups went through, as they should. {why}")
        return report("per_key_limit", False, said, "10 of 14, counted in rl:<api key>:<second>", f"{ok} of 14")
    if ok != 10:
        stands = max(map(int, counters.values()))
        hint = (" The first ten were refused, and the rest went through: the answer is turned round. True means that this lookup may go through." if got == [429] * 10 + [200] * 4 else
                f" The counter stands at {stands} after 14 lookups. Every lookup must add 1 to it, once." if stands > 14 else
                " Count first, then compare: count <= LIMIT." if ok in (9, 11) else "")
        return report("per_key_limit", False, f"One key sent 14 lookups within one second and {ok} went through; the limit is 10.{hint}",
                      "10 of 14", f"{ok} of 14")
    for _ in range(4):
        key, start = fresh("alice"), wait_until(0.05, 1)
        st = together(40, "/pin/411001", key)
        burst_ok = st.count(200)
        if time.time() < math.floor(start) + 1 and not next_second(key):
            break
    else:
        return report("per_key_limit", False, BUSY)
    if odd := [s for s in st if s not in (200, 429)]:
        return crashed("per_key_limit", f"Of 40 lookups sent at the same moment, {len(odd)} were answered with {odd[0]}.")
    if burst_ok > 10:
        return report("per_key_limit", False, f"One after the other, 10 of 14 lookups went through, as they should. But of 40 lookups sent at "
                      f"the same moment, {burst_ok} did. Reading the count and writing it back are two steps, and other requests come in "
                      "between. INCR adds 1 and answers with the new count in a single step.", "10 of 40", f"{burst_ok} of 40")
    left = dict_left()
    if left and left[1]:
        return report("per_key_limit", False, f"Redis counts now, and the limit holds. But line {left[0]} of limiter.py still works with _counts, so each copy also keeps one more entry in its own memory for every "
                      "key and second, for ever. Take it out: Redis has the count.", "no _counts in allow()", f"_counts in line {left[0]}")
    for _ in range(3):  # a computer that stands still for a moment sends fewer lookups, or many of them late: once more then
        run = uuid.uuid4().hex[:8]
        script_env = {"TARGET": LB, "ALICE": f"alice-{run}", "BOB": f"bob-{run}"}
        m = labbox_k6.run(PER_KEY, env=script_env)
        if calm := m["max_ms"] < 500 and m["requests"] > 30 * SECONDS:  # alice sends 30 a second, and bob 4
            break
    c = m["counts"]
    alice = c.get("ok_alice", 0) / SECONDS
    labbox_k6.report_metric("alice_per_second", round(alice, 1), target=round(most_allowed(10), 1), better="lower")
    labbox_k6.report_metric("p95_ms", m["p95_ms"], target=50, better="lower")
    if c.get("other", 0):
        return crashed("per_key_limit", f"{c['other']} request(s) failed with something other than 200 or 429.")
    if not calm and (alice > most_allowed(10) + 1 or alice < 8 or c.get("ok_bob", 0) < c.get("sent_bob", 0)):
        return report("per_key_limit", False, BUSY)
    if alice > most_allowed(10) + 1:  # 14.3; each server counting on its own lets about 20 through
        return report("per_key_limit", False, f"alice sent 30 a second and got {alice:.0f} a second through: each server "
                      "counts on its own, so she gets 10 on each. Count in Redis, where both servers see the same number.",
                      "about 10 a second", f"{alice:.0f} a second")
    if alice < 5:
        return report("per_key_limit", False, f"alice sent 30 a second for {SECONDS} seconds, and after her first lookups nothing went "
                      "through any more. Every second needs a counter of its own: put the current second into its name, "
                      "rl:<api key>:<second>.", "about 10 a second", f"{alice:.1f} a second")
    if c.get("ok_bob", 0) < c.get("sent_bob", 0):
        return report("per_key_limit", False, f"alice flooded, and bob, who sent only 4 a second, got {c.get('ok_bob', 0)} of his "
                      f"{c.get('sent_bob', 0)} lookups through. They seem to share one counter. Each API key needs its own: put the key into the "
                      "counter's name, rl:<api key>:<second>.", f"{c.get('sent_bob', 0)} through", f"{c.get('ok_bob', 0)} through")
    if alice < 8:
        return report("per_key_limit", False, f"alice only got {alice:.1f} a second through; the limit is 10.", "about 10 a second", f"{alice:.1f} a second")
    p95, note = m["p95_ms"], ""
    if p95 > 50:  # once more; and a computer that is slow for /health too is not the limiter's fault
        m = labbox_k6.run(PER_KEY, env={**script_env, "ALICE": fresh("alice"), "BOB": fresh("bob")})
        p95 = min(p95, m["p95_ms"])
        if p95 > 50 and (m["p50_ms"] < 45 or machine_p95() > 15):  # something slow in allow() makes every lookup slow, not only some
            note = " (This computer is busy right now, so the times are higher than usual.)"
            labbox_k6.report_metric("p95_ms", p95)  # without a target: the page would show "not yet" beside a task that is done
        elif p95 > 50:
            return report("per_key_limit", False, f"The limit works, but 5 of 100 lookups took more than {p95:.0f} ms. A lookup needs about "
                          "20 ms for the database and well under 1 ms for Redis. What else happens in allow()?", "under 50 ms", f"{p95:.0f} ms")
        else:
            labbox_k6.report_metric("p95_ms", p95, target=50, better="lower")
    report("per_key_limit", True, f"10 of 14 within one second, and 10 of 40 sent at one moment. Under load, alice got {c.get('ok_alice', 0)} lookups through in {SECONDS} seconds: "
           f"at most 10 in each second on the clock, and the test touched {SECONDS + 1} of those. Bob was untouched, p95 {p95:.0f} ms, on both servers.{note} "
           "One count in Redis, shared by every copy of the app." + (f" (The empty _counts in line {left[0]} of limiter.py is not needed any more.)" if left else ""))


def keys_expire():
    for _ in range(3):  # a counter lives for two seconds: on a very busy computer it can be gone before the look
        alice = fresh("alice")
        got = codes(LB, alice, 8)
        keys = {k: R.ttl(k) for k in R.scan_iter(f"rl:{alice}:*", count=1000)}
        if keys:
            break
    if odd := [c for c in got if c not in (200, 429)]:
        return crashed("keys_expire", f"Some lookups were answered with {odd[0]}, not with 200 or 429.")
    if not keys:
        return report("keys_expire", False, f"There are no counters in Redis for the test's lookups. {no_counter()}", "rl:<api key>:<second>", "no such key")
    forever = [k for k, ttl in keys.items() if ttl == -1]
    if forever:
        key = fresh("alice")
        sent = [w[1] for w in seen_in_redis(key) if len(w) > 2 and w[0].upper() in ("EXPIRE", "PEXPIRE", "EXPIREAT", "PEXPIREAT")]
        why = (" Redis saw no EXPIRE for a lookup. (Without an await in front of it, or an execute() after it, a command is never sent.)" if not sent else
               f" The lifetime went to {sent[0]}, and that is not the name of a counter." if not re.fullmatch(rf"rl:{key}:[0-9]+", sent[0]) else "")
        return report("keys_expire", False, f"{len(forever)} of {len(keys)} counters never expire: every second leaves one "
                      f"key behind, for ever, for every partner. Give each a lifetime of 2 seconds, in the same step as the count.{why}",
                      "a TTL on every key", f"{len(forever)} without one")
    longest = max(keys.values())
    if longest > 2:
        return report("keys_expire", False, f"The counters have a lifetime of {longest} seconds, and the task asks for 2. Each one is needed for a single second: "
                      "what lives longer only fills Redis.", "2 seconds", f"{longest} seconds")
    key = fresh("alice")
    if apart := came_apart(f"rl:{key}:", lambda: codes(LB, key, 1)):
        return report("keys_expire", False, f"Every counter has a lifetime now, but it reaches Redis as a separate command: {apart}. If the app "
                      "stops between the two, that counter stays for ever. Send both in one transaction (a pipeline with "
                      "transaction=True), or use INCREX, which does both at once.", "one step", "two steps")
    if once := [k for k in R.scan_iter(f"rl:{key}:*", count=1000) if R.ttl(k) == -1]:
        return report("keys_expire", False, f"A partner who asks only once in a second leaves a counter that stays for ever: after one single lookup, {once[0]} has "
                      "no lifetime. A counter that does not exist yet cannot get one, so the first step must be the count, and EXPIRE comes after it.",
                      "a lifetime after the first lookup", "TTL -1, no lifetime")
    report("keys_expire", True, "Every counter disappears by itself within seconds, and gets its lifetime in the same step as the count: "
           "Redis keeps only the seconds that still matter.")


ORDER = " The script reads its numbers from ARGV[1], ARGV[2] and ARGV[3]: does args hold them in that order?"


def bucket_by_hand(name: str, tokens: float, ago: float, ask) -> tuple[int, float | None]:
    """Puts a bucket into Redis as it was `ago` seconds ago (a time in the future when ago is below 0), and lets ask() send one request:
    the status it got, and the tokens that are left."""
    R.hset(name, mapping={"tokens": tokens, "ts": time.time() - ago})
    R.expire(name, 60)
    return ask().status_code, tokens_in(name)


def bucket_name_wrong(key: str) -> tuple | None:
    """The script was not called for bucket:<api key>: which key did it work on?"""
    if R.type(f"bucket:{key}") == "hash":
        return None
    other = next((k for k in (key, "bucket", "bucket:{key}", "bucket:", f"bucket: {key}", f"bucket{key}") if R.type(k) == "hash"), None)
    found = f" Your script works on the key {other}." if other else ""
    braces = " The braces went to Redis as they are: is there an f in front of the text?" if other and "{" in other else ""
    return (f"There is no hash bucket:{key} in Redis for the test's key.{found}{braces} Call the script with bucket:<api key> in keys: one bucket for each partner.",
            "bucket:<api key>", other or "no such key")


def atomic_bucket():
    name = None
    for _ in range(2):
        key = fresh("race")
        name = f"bucket:{key}"
        m = labbox_k6.run(AT_ONCE, env={"TARGET": LB, "KEY": key, "N": "40"})
        ended = time.time()
        ok, other, most = m["counts"].get("ok", 0), m["counts"].get("other", 0), most_tokens(10, 10, m) + 1
        if other:
            return crashed("atomic_bucket", f"{other} of 40 lookups failed with something other than 200 or 429.", hint="\"must be real number, "
                           "not str\" means that the script's answer, which is text, was used as a number: turn it into a float. "
                           "\"attempt to compare\" or \"arithmetic\" is a mistake in the Lua script.")
        status, left = bucket_by_hand(f"bucket:{key}-empty", 0, -30, lambda: call("GET", LB + "/pin/411001", key + "-empty")) if ok > most else (429, 0)
        if status == 200 and left is not None and left > 1:
            return report("atomic_bucket", False, f"40 requests for one key arrived at the same moment and {ok} went through. No race is needed for that: Check put an empty bucket into Redis, and after one "
                          f"lookup it held {left:.0f} tokens, although none had arrived. The refill fills it up at every request. The bucket holds the smaller of two numbers, its capacity and what it has now: "
                          "math.min.", "about 10", ok)
        if status == 200:
            return report("atomic_bucket", False, f"40 requests for one key arrived at the same moment and {ok} went through. No race is needed for that: a key whose bucket is empty gets through "
                          "even with a single lookup. The script says how long to wait, as text, like \"0.1\". What does take() make of it? float() keeps the fraction. Cut to 0, it means go through.",
                          "about 10", ok)
        if ok > most:
            return report("atomic_bucket", False, f"40 requests for one key arrived at the same moment and {ok} went through; a "
                          "full bucket holds 10. Requests read the same tokens before any wrote them back: let the Lua script "
                          "read, decide and write in one step.", "about 10", ok)
        if ok < 10:
            if wrong := bucket_name_wrong(key):
                return report("atomic_bucket", False, *wrong)
            twice = re.search(r"\bbucket\(", source("limiter.py")) and re.search(r"\br\.(hset|hgetall)\(", source("limiter.py"))
            return report("atomic_bucket", False, f"Only {ok} of 40 went through; a fresh bucket holds 10 tokens."
                          + (" The script is called, and the lines that read and write in Python are still there: each request pays twice." if twice else ORDER if ok < 2 else ""),
                          "about 10", ok)
    if wrong := bucket_name_wrong(key):
        return report("atomic_bucket", False, *wrong)
    # Once more, and now every request waits in front of Redis until all are there: no luck is involved.
    t0 = time.time()
    crowd = together(40, "/pin/411001", fresh("race")).count(200)
    if crowd > 11 + int((time.time() - t0) * 10):
        return report("atomic_bucket", False, f"40 requests for one key reached Redis in the same instant and {crowd} went through; a full bucket holds 10. Requests read the same tokens before any "
                      "wrote them back. (An asyncio.Lock does not help: the other server has one of its own.) Let the Lua script read, decide and write in one step.", "about 10", crowd)
    time.sleep(max(0, ended + 2.5 - time.time()))  # 25 tokens arrive, and 10 fit
    m = labbox_k6.run(AT_ONCE, env={"TARGET": LB, "KEY": key, "N": "40"})
    again, most = m["counts"].get("ok", 0), most_tokens(10, 10, m) + 1
    if again < 8:
        return report("atomic_bucket", False, f"The first burst was right, but 2.5 seconds later the same key got only {again} lookups "
                      "through. The bucket does not fill up again: the script must add the tokens earned since `last`, at `rate` a "
                      "second.", "about 10", again)
    if again > most:
        time.sleep(1.5)  # 15 more tokens arrive: a bucket with a cap keeps 10 of them, and this lookup takes one
        codes(LB, key, 1)
        left = tokens_in(name)
        if left is not None and left < 10:
            return report("atomic_bucket", False, f"The first burst of 40 went well by chance, but in a second one {again} went through at the "
                          "same moment; a full bucket holds 10. Requests read the same tokens before any wrote them back: let the Lua "
                          "script read, decide and write in one step.", "about 10", again)
        return report("atomic_bucket", False, f"The first burst was right, but after 2.5 quiet seconds the same key got {again} lookups "
                      "through at once. 25 tokens arrived, and the bucket kept them all: it may never hold more than its capacity, 10.",
                      "about 10", again)
    one = lambda key: lambda: call("GET", LB + "/pin/411001", key)
    late, back = fresh("race"), fresh("race")
    if bucket_by_hand(f"bucket:{late}", 0, 2, one(late))[0] != 200:
        return report("atomic_bucket", False, "The bursts were right. But Check put an empty bucket into Redis that was counted 2 seconds ago, and the next lookup was refused, although 20 tokens had "
                      "arrived since. The script decides first and adds them afterwards: the refill belongs above the line `if tokens >= cost`.", "200", "429")
    if bucket_by_hand(f"bucket:{back}", 5, -30, one(back))[0] != 200:
        return report("atomic_bucket", False, "The bursts were right. But Check put a bucket with 5 tokens into Redis whose time lies 30 seconds ahead, as after a clock that was set back, and the lookup was "
                      "refused: a negative time took tokens away. The time that has passed counts as 0 at least: math.max(0, now - last).", "200, and 4 tokens left", "429")
    code = code_of("limiter.py")
    if re.search(r"\[\s*RATE\s*,\s*CAPACITY\b", code) and re.search(r"capacity\s*=\s*tonumber\(ARGV\[1\]\)", code):
        return report("atomic_bucket", False, "Everything works today, but only because CAPACITY and RATE are both 10. args gives the script RATE first, and it reads its capacity from ARGV[1], the first "
                      "one. Put them in the script's order: capacity, rate, cost.", "CAPACITY, RATE, 1", "RATE, CAPACITY, 1")
    report("atomic_bucket", True, f"40 requests at the same moment, through two servers: {ok} went through, and {again} more after a "
           "rest of 2.5 seconds. Redis ran each bucket update as one step, so no two requests spent the same token.")


def atomic_cost():
    for _ in range(4):
        key = fresh("bulk")
        t0 = time.time()
        first, second = bulk(LB, key, 10), bulk(LB, key, 10)
        if time.time() - t0 < 0.8:  # a second later, the bucket is full again
            break
    else:
        return report("atomic_cost", False, BUSY)
    if 500 in (first.status_code, second.status_code):
        return crashed("atomic_cost", "Bulk lookups end in 500: first make atomic_bucket pass.")
    if first.status_code != 200 or second.status_code != 429:
        return report("atomic_cost", False, "A bulk lookup of 10 should take all 10 tokens, so another bulk of 10 right after it is refused. "
                      f"The answers were {first.status_code}, then {second.status_code}. The script takes as many tokens as its cost "
                      "argument says.", "200, then 429", f"{first.status_code}, then {second.status_code}")
    few = fresh("bulk")
    status, left = bucket_by_hand(f"bucket:{few}", 5, -30, lambda: bulk(LB, few, 10))
    if status == 200:
        return report("atomic_cost", False, "A bulk lookup of 10 met a bucket with 5 tokens and went through all the same. The script has to know the whole cost when it decides: it is the third of its "
                      "arguments, ARGV[3].", 429, 200)
    if status == 429 and left is not None and left < 4.9:
        return report("atomic_cost", False, f"A bulk lookup of 10 met a bucket with 5 tokens and was refused. That is right, but it took {5 - left:.0f} of them all the same. A bulk pays for all of its "
                      "PIN codes or for none: ask the script once, with the whole cost.", "5 tokens left", f"{left:.0f} left")
    t0 = time.time()
    crowd = together(10, "/pin/bulk", fresh("bulk"), data={"pins": PINS[:5]}).count(200)
    if crowd > (10 + int((time.time() - t0) * 10)) // 5:
        return report("atomic_cost", False, f"10 bulk lookups of 5 reached Redis in the same instant and {crowd} went through: {crowd * 5} lookups from a bucket of 10 tokens. The cost must be asked and "
                      "taken inside the script, in its one step: ARGV[3] is there for it.", "2", crowd)
    m = labbox_k6.run(AT_ONCE, env={"TARGET": LB, "KEY": fresh("bulk"), "N": "10", "PINS": "411001,560001,110001,600001,700001"})
    ok, most = m["counts"].get("ok", 0), most_tokens(10, 10, m) // 5
    if ok > most:
        return report("atomic_cost", False, f"10 bulk lookups of 5 arrived at once and {ok} went through: {ok * 5} lookups from "
                      "a bucket of 10 tokens. Take the whole cost inside the script.", "2", ok)
    if ok < 2:
        return report("atomic_cost", False, f"Only {ok} of 10 bulk lookups of 5 went through; a full bucket pays for 2.{ORDER}", "2", ok)
    report("atomic_cost", True, f"10 bulk lookups of 5 at once: {ok} went through, as many as the bucket could pay for. Cost and "
           "tokens are settled in the same atomic step.")


def tokens_in(name: str) -> float | None:
    saved = R.hget(name, "tokens") if R.type(name) == "hash" else None
    return float(saved) if saved else None


def empty(name: str, tokens: float = 0):
    """An empty bucket that stays empty for 30 seconds: its time lies in the future, so nothing has arrived since."""
    R.hset(name, mapping={"tokens": tokens, "ts": time.time() + 30})
    R.expire(name, 60)


ARGS = "the comment above the script: the key's capacity and rate, everyone's capacity and rate, and the cost last"


def global_limit():
    for _ in range(3):
        time.sleep(0.5)
        R.delete("bucket:all")  # a new bucket is full
        prefix = fresh("p")
        m = labbox_k6.run(GLOBAL, env={"TARGET": LB, "PREFIX": prefix})
        everyone = tokens_in("bucket:all")
        if m["max_ms"] < 400 and m["requests"] > 72 * SECONDS:  # else this computer was too slow to send 80 a second
            break
    total = m["counts"].get("ok_total", 0) / SECONDS
    # The most that a right limiter lets through: a full bucket of 50, and 50 a second until the last answer. So the page never shows "not yet" next to a passed task.
    most = (50 + 50 * (SECONDS + m["max_ms"] / 1000)) / SECONDS
    labbox_k6.report_metric("total_per_second", round(total, 1), target=round(most, 1), better="lower")
    if m["counts"].get("other", 0):
        return crashed("global_limit", f"{m['counts']['other']} request(s) failed with something other than 200 or 429.")
    if not m["counts"].get("other", 0) and m["requests"] <= 72 * SECONDS:
        return report("global_limit", False, BUSY)
    if total > max(74, most + 1):  # everyone's bucket: 50 at once, then 50 a second, about 67 a second over 3 seconds; none lets 80 through
        if everyone is None:
            why = ("Each stayed under its own limit, and nobody asked everyone's bucket. take() must call the two-bucket script, buckets, with "
                   "bucket:all as the second name in keys.")
        elif everyone < 0:
            why = (f"Everyone's bucket pays, but nobody asks whether it holds enough: it stands at {everyone:.0f} tokens now. A request goes "
                   "through only if both buckets hold its cost.")
        elif everyone > 49:
            why = ("take() uses the two-bucket script, but everyone's bucket is still full after all these lookups: it never pays. The TODO in "
                   "the script says what is missing.")
        else:
            why = f"Everyone's bucket is asked and pays. Are its numbers those of EVERYONE, 50 and 50? Compare the order of args with {ARGS}."
        return report("global_limit", False, f"10 partners together sent 80 a second and {total:.0f} a second got through. {why}",
                      "about 50 to 67 a second", f"{total:.0f} a second")
    if total and (tokens_in(f"bucket:{prefix}-0") or 0) > 10.5:
        return report("global_limit", False, f"Only {total:.0f} a second got through, and the bucket of a single key holds more than 10 tokens: it has everyone's numbers, and everyone's bucket has the key's. "
                      "Either the two names in keys or the numbers in args stand the wrong way round. In both, the key comes first and everyone second.", "about 50 to 67 a second", f"{total:.0f} a second")
    if 0 < total < 40 and m["max_ms"] > 1000:  # while nobody asks, a full bucket gains nothing
        return report("global_limit", False, BUSY)
    if total < 40:
        what = "Every lookup was refused." if total == 0 else f"Only {total:.0f} a second got through; everyone's bucket allows 50."
        return report("global_limit", False, f"{what} Compare the order of args with {ARGS}.", "about 50 to 67 a second", f"{total:.0f} a second")
    if everyone is None:
        times = {R.hget(f"bucket:{prefix}-{n}", "ts") for n in range(10)} - {None}  # both buckets of a request are written with the same time
        other = next((k for k in R.scan_iter("*", count=1000) if not k.startswith(f"bucket:{prefix}") and R.type(k) == "hash" and R.hget(k, "ts") in times), None)
        return report("global_limit", False, f"All keys together are limited, but there is no bucket:all in Redis{f': yours is called {other}' if other else ''}. Every server and every program that looks at "
                      "Pinpoint's limits knows it under the name bucket:all.", "bucket:all", other or "no such key")
    # All or nothing: a refused request must leave both buckets as they were.
    key = fresh("fair")
    empty("bucket:all")
    status, mine = call("GET", LB + "/pin/411001", key).status_code, tokens_in(f"bucket:{key}")
    if status == 429 and mine is not None and mine < 9.5:
        return report("global_limit", False, "Everyone's bucket was empty, so a lookup was refused, and still it cost the partner a token of "
                      f"its own bucket ({mine:.0f} of 10 left). Check and pay both buckets in one call of the two-bucket script: all or "
                      "nothing.", "10 tokens left", f"{mine:.0f} left")
    if status == 429 and mine is not None and mine > 10.5:
        return report("global_limit", False, f"The own bucket of a new key holds {mine:.0f} tokens. No plan is set for that key, so it is a free "
                      "one, and a free key's bucket holds 10. Which numbers does the call give the script for the key's bucket?",
                      "10 tokens", f"{mine:.0f}")
    R.delete("bucket:all")
    key = fresh("fair")
    empty(f"bucket:{key}")
    status, everyone = call("GET", LB + "/pin/411001", key).status_code, tokens_in("bucket:all")
    if everyone is not None and everyone < 48.5:
        return report("global_limit", False, f"A new bucket for everyone holds only {everyone:.0f} tokens, and EVERYONE allows {50} at once. The third number in args is everyone's capacity: "
                      'EVERYONE["capacity"].', "50 tokens", f"{everyone:.0f}")
    if status == 429 and everyone is not None and everyone < 49.5:
        return report("global_limit", False, "A partner's own bucket was empty, so its lookup was refused, and still it cost a token of "
                      f"everyone's bucket ({everyone:.0f} of 50 left). Check and pay both buckets in one call of the two-bucket script: "
                      "all or nothing.", "50 tokens left", f"{everyone:.0f} left")
    # Both short: until both can pay. Debts make the two waits long enough to tell them apart in whole seconds.
    for mine, everyone in ((-25, -79), (-15, -129)):  # 2.6 s and 1.6 s, then 1.6 s and 2.6 s
        key = fresh("fair")
        empty(f"bucket:{key}", mine)
        empty("bucket:all", everyone)
        r = call("GET", LB + "/pin/411001", key)
        R.delete("bucket:all")
        ra = r.headers.get("Retry-After", "nothing")
        if r.status_code != 429 or ra != "3":
            return report("global_limit", False, f"Both buckets were short: the key's own needed {(1 - mine) / 10} s to hold a token again, "
                          f"everyone's {(1 - everyone) / 50} s. The answer was {r.status_code} with Retry-After: {ra}, but it takes 3 whole "
                          "seconds until both can pay. When both are short, the script returns the longer of the two waits, not the last "
                          "one, and not their sum.", 3, ra)
    report("global_limit", True, f"80 a second came in from 10 partners, {total:.0f} a second got through: a full shared bucket of 50, then "
           "50 a second. A refused lookup cost nobody a token, and with both buckets short the longer wait counts. The database is safe.")


def plan_limits():
    R.delete("bucket:all")  # a new bucket is full
    pro, free = fresh("shop"), fresh("bank")  # a name says nothing about the plan
    codes(LB, pro, 4)  # both copies have seen it as a free key; then the sales team makes it pro
    R.set(f"plan:{pro}", "pro", ex=120)
    time.sleep(1.2)
    m = labbox_k6.run(ONE_KEY, env={"TARGET": LB, "KEY": pro, "RATE": "60"})
    pro_rate, other = m["counts"].get("ok", 0) / SECONDS, m["counts"].get("other", 0)
    slow = m["max_ms"] > 500 or m["requests"] < 54 * SECONDS  # this computer could not send 60 a second
    time.sleep(1.2)
    m = labbox_k6.run(ONE_KEY, env={"TARGET": LB, "KEY": free, "RATE": "20"})
    free_rate, other = m["counts"].get("ok", 0) / SECONDS, other + m["counts"].get("other", 0)
    if other:
        return crashed("plan_limits", f"{other} request(s) failed with something other than 200 or 429.")
    if (slow or m["max_ms"] > 500 or m["requests"] < 18 * SECONDS) and not (34 <= pro_rate <= 46 and 11 <= free_rate <= 15):
        return report("plan_limits", False, BUSY)
    if pro_rate == 0:
        return report("plan_limits", False, f"Every lookup of a pro key was refused. Compare the order of args with {ARGS}.",
                      "about 40 a second", "0")
    if pro_rate <= 15:
        born = fresh("shop")
        R.set(f"plan:{born}", "pro", ex=120)
        m = labbox_k6.run(ONE_KEY, env={"TARGET": LB, "KEY": born, "RATE": "60"})
        if (new_rate := m["counts"].get("ok", 0) / SECONDS) > 34:
            return report("plan_limits", False, f"A key that is pro from its first lookup on gets {new_rate:.0f} a second. But one that was free "
                          f"before, and then became pro, still gets {pro_rate:.0f}: the app remembers its old plan. Ask plan_of() for every "
                          "request, so that a new plan counts at once.", "about 40 a second", f"{pro_rate:.0f}")
        return report("plan_limits", False, f"A pro key (plan:<key> = pro in Redis) got only {pro_rate:.0f} a second, a free "
                      "key's share. Look the plan up with plan_of() and use its capacity and rate.", "about 40 a second", f"{pro_rate:.0f}")
    if pro_rate < 34:
        return report("plan_limits", False, f"A pro key sending 60 a second got {pro_rate:.0f} a second through. The pro plan has two "
                      "numbers, a capacity of 30 and a rate of 30 a second: use both of them.", "about 40 a second", f"{pro_rate:.0f}")
    if pro_rate > 46:
        return report("plan_limits", False, f"A pro key sending 60 a second got {pro_rate:.0f} through; the pro plan allows "
                      "30 at once, then 30 a second.", "about 40 a second", f"{pro_rate:.0f}")
    if not 11 <= free_rate <= 15:
        return report("plan_limits", False, f"A free key sending 20 a second got {free_rate:.0f} a second through; the free plan allows 10 "
                      "at once, then 10 a second.", "about 13 a second", f"{free_rate:.0f}")
    for plan in ("pro", "free"):
        key = fresh("shop")  # a new key: the buckets of the two others are empty now
        if plan == "pro":
            R.set(f"plan:{key}", "pro", ex=60)
        R.delete("bucket:all")
        status = codes(LB, key, 1)
        left = tokens_in("bucket:all")
        if status == [200] and left is not None and not 48.5 < left < 49.5:
            return report("plan_limits", False, f"Both keys get what their plan says. But after one lookup of a {plan} key, a new bucket for everyone holds {left:.0f} tokens, and 49 would be right: it "
                          f"keeps the numbers of EVERYONE, 50 and 50, whatever the plan is. Compare the order of args with {ARGS}.", "49 tokens left", f"{left:.0f} left")
    report("plan_limits", True, f"Over 3 seconds, pro: {pro_rate:.0f} a second, free: {free_rate:.0f} a second (each a full "
           "bucket, then its plan's rate). Partners get what they pay for.")


# ------------------------------------------------------------------ Part 3: in production

LIMITS = ("X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset")


def next_midnight(tz) -> int:
    now = datetime.now(tz)
    return int((now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


def quota_name(key: str) -> str:
    return f"quota:{key}:{datetime.now(INDIA):%Y-%m-%d}"


def trial_key(used: int = 0) -> str:
    """A new key on the trial plan, 20 lookups a day, that has used some of them today."""
    key = fresh("trial")
    R.set(f"plan:{key}", "trial", ex=300)
    if used:
        R.set(quota_name(key), used, ex=300)
    return key


def not_at_midnight():
    """A new day in India would mix up the counts. When it begins within the next 20 seconds, wait for it."""
    if (left := next_midnight(INDIA) - time.time()) < 20:
        time.sleep(left + 1)


def reset_hint(reset: str) -> str | None:
    """None when X-RateLimit-Reset is the next midnight in India; otherwise what it seems to be, if that is clear."""
    if reset.isdigit() and abs(int(reset) - next_midnight(INDIA)) <= 2:
        return None
    if reset.isdigit() and abs(int(reset) - next_midnight(timezone.utc)) <= 2:
        return " That is midnight in UTC, 5 h 30 min after India's."
    if reset.isdigit() and int(reset) < 10**9:
        return " It should be a Unix time (seconds since 1970), not seconds from now."
    return ""


def refusal_wrong(r: requests.Response, what: str, limit: int, left: int) -> tuple | None:
    """What is wrong with the three headers of a refusal, as the message, the expected and the real value. None when all is well."""
    if missing := [name for name in LIMITS if name not in r.headers]:
        return f"{what} has no {missing[0]} header. Send all three on refusals too: that is when a partner needs them most.", missing[0], "nothing"
    lim, rem, reset = (r.headers[name] for name in LIMITS)
    if rem != str(left):
        return (f"{what} says X-RateLimit-Remaining: {rem}, but {left} are left today. A refused request takes nothing from the day, and says "
                "what is really left."), left, rem
    if lim != str(limit):
        return f"{what} says X-RateLimit-Limit: {lim}. It is the daily number of the key's plan, {limit}.", limit, lim
    if (hint := reset_hint(reset)) is not None:
        want = next_midnight(INDIA)
        return f"{what} says X-RateLimit-Reset: {reset}. It is the next midnight in India as a Unix time, {want}.{hint}", want, reset
    return None


def ratelimit_headers():
    not_at_midnight()
    for _ in range(4):
        key = fresh("hdr")
        seen = []
        for _ in range(3):
            seen.append(call("GET", LB + "/pin/411001", key))
            time.sleep(0.15)
        time.sleep(0.6)  # the bucket is full again
        t0 = time.time()
        paid, refused = bulk(LB, key, 10), bulk(LB, key, 10)
        if time.time() - t0 < 0.8:  # a second later, the second one fits too
            break
    else:
        return report("ratelimit_headers", False, BUSY)
    if 500 in [r.status_code for r in [*seen, paid, refused]]:
        return crashed("ratelimit_headers", "A lookup ends in 500.", hint="A header's value must be text, so numbers need str(...).")
    h = seen[0].headers
    if missing := [name for name in LIMITS if name not in h]:
        return report("ratelimit_headers", False, f"A lookup's answer has no {missing[0]} header: partners cannot see their "
                      "quota. Every answer needs X-RateLimit-Limit, X-RateLimit-Remaining and X-RateLimit-Reset.")
    lim = h["X-RateLimit-Limit"]
    rem = [r.headers.get("X-RateLimit-Remaining") for r in seen]
    if lim != "1000":
        return report("ratelimit_headers", False, f"X-RateLimit-Limit says {lim}; it is the daily quota of a free key: 1000.", "1000", lim)
    if rem == ["1000"] * 3:
        return report("ratelimit_headers", False, "The headers are there, but X-RateLimit-Remaining says 1000 after every lookup, because "
                      "use_quota() in limiter.py does not count yet. Do that task, a daily quota, first.", "999, 998, 997", "1000, 1000, 1000")
    if rem == ["1", "2", "3"]:
        return report("ratelimit_headers", False, "X-RateLimit-Remaining counts up: 1, 2, 3. Those are the lookups that were used. The number comes from use_quota() in limiter.py, which has to return how "
                      "many are left: the plan's daily number minus the total.", "999, 998, 997", "1, 2, 3")
    if rem != ["999", "998", "997"]:
        return report("ratelimit_headers", False, f"Three lookups from a fresh key said X-RateLimit-Remaining {', '.join(map(str, rem))}: "
                      "it should be the lookups left today after each one.", "999, 998, 997", ", ".join(map(str, rem)))
    reset, want = h["X-RateLimit-Reset"], next_midnight(INDIA)
    if (hint := reset_hint(reset)) is not None:
        return report("ratelimit_headers", False, f"X-RateLimit-Reset is {reset!r}; it should be the next midnight in India as a "
                      f"Unix time, {want}.{hint}", want, reset)
    if refused.status_code != 429:
        return report("ratelimit_headers", False, "Two bulk lookups of 10 right after each other should be an answer and a refusal, but they "
                      f"were {paid.status_code} and {refused.status_code}: the per-second limit in guard() no longer works.",
                      "200, then 429", f"{paid.status_code}, then {refused.status_code}")
    if wrong := refusal_wrong(refused, "A bulk of 10 that the per-second limit refused, after 13 lookups,", 1000, 987):
        return report("ratelimit_headers", False, *wrong)
    key = trial_key(used=18)
    big = bulk(LB, key, 3)
    if big.status_code == 429:
        left = max(0, 20 - int(R.get(quota_name(key)) or 0))
        if wrong := refusal_wrong(big, f"A bulk of 3 that the quota refused, with {left} of 20 left,", 20, left):
            return report("ratelimit_headers", False, *wrong)
    over = call("GET", LB + "/pin/411001", trial_key(used=20))
    if over.status_code == 429 and (wrong := refusal_wrong(over, "A lookup that the quota refused, with today's 20 used up,", 20, 0)):
        return report("ratelimit_headers", False, *wrong)
    report("ratelimit_headers", True, "Every answer says the daily quota (1000), what is left (999, 998, 997) and when it "
           "renews (midnight in India), and so does every 429, from the per-second limit and from the quota. Partners can pace themselves.")


def daily_quota():
    not_at_midnight()
    key = trial_key()
    got = []
    for _ in range(24):
        asked = time.time()
        got.append(call("GET", LB + "/pin/411001", key))
        time.sleep(0.13)  # under 10 a second, so only the daily quota can refuse
    st = [r.status_code for r in got]
    if 500 in st:
        return crashed("daily_quota", "A lookup ends in 500.")
    ok = st.count(200)
    if ok == 24:
        return report("daily_quota", False, "A trial key (20 lookups a day) made 24 and all went through. use_quota() has to count today's "
                      "lookups in Redis, under quota_key(key), and to return -1 for a request that does not fit into the day any more.",
                      "20 of 24", "24 of 24")
    if (first := got[0].headers.get("X-RateLimit-Remaining")) not in (None, "19", "20"):  # only when the headers of the next task are there already
        return report("daily_quota", False, f"After the first lookup of a trial key, X-RateLimit-Remaining says {first}. use_quota() has to return how many are left today, 19 of 20, not how many were used.",
                      "19", first)
    if ok != 20:
        hint = " The 20th lookup is still allowed: only a total above the daily number is too many." if ok == 19 else ""
        return report("daily_quota", False, f"A trial key (20 lookups a day) got {ok} of 24 through.{hint}", "20 of 24", f"{ok} of 24")
    ra = got[-1].headers.get("Retry-After", "")
    want, late = next_midnight(INDIA) - time.time(), 5 + time.time() - asked  # the last answer itself may have taken seconds
    if not ra.isdigit() or abs(int(ra) - want) > late:
        hint = " That is how long until midnight in UTC; Pinpoint's days end at midnight in India." if ra.isdigit() and \
            abs(int(ra) - (next_midnight(timezone.utc) - time.time())) <= late else ""
        return report("daily_quota", False, f"Refused for the day, the answer says Retry-After: {ra or 'nothing'}. The quota "
                      f"renews at midnight in India, {int(want)} seconds from now.{hint}", int(want), ra)
    name = quota_name(key)
    ttl = R.ttl(name)
    if ttl == -2:
        return report("daily_quota", False, f"No {name} key in Redis: count under quota_key(key).")
    if ttl == -1:
        return report("daily_quota", False, f"{name} never expires: every key and every day would leave one behind. Let it "
                      "expire by itself after today has ended in India.")
    end = R.expiretime(name)
    if abs(end - next_midnight(INDIA) - 60) > 5:
        far = end - time.time() > 400 * 86400
        clock = f"{datetime.fromtimestamp(end, INDIA):{'%H:%M:%S on %d %B %Y' if far else '%H:%M:%S on %d %B'}}"
        why = (" A Unix time was given where a number of seconds belongs: ex counts from now, exat is a moment." if far else
               " 05:30 in India is midnight in UTC." if abs(end - next_midnight(timezone.utc)) <= 65 else
               " A request in the last second of the day could find its counter gone." if abs(end - next_midnight(INDIA)) <= 5 else "")
        return report("daily_quota", False, f"The day's counter ends at {clock}, by the clock in India.{why} It has to end 60 seconds after "
                      "today has ended in India: next_midnight() + 60, as a Unix time (EXAT in INCREX, or EXPIREAT).", "00:01:00", clock)
    key = trial_key()
    bulk(LB, key, 10)
    if R.get(quota_name(key)) != "10":
        return report("daily_quota", False, f"A bulk lookup of 10 PIN codes used {R.get(quota_name(key)) or 0} of the day's lookups. It must "
                      "use 10: count its cost.", 10, R.get(quota_name(key)) or 0)
    for _ in range(2):
        key = fresh("free")
        st = together(10, "/pin/411001", key)
        if odd := [s for s in st if s not in (200, 429)]:
            return crashed("daily_quota", f"Of 10 lookups sent at the same moment, {len(odd)} were answered with {odd[0]}.")
        passed, counted = st.count(200), int(R.get(quota_name(key)) or 0)
        if counted < passed:
            return report("daily_quota", False, f"{passed} lookups were answered at the same moment, but the day's counter says {counted}. "
                          "Reading the count and writing it back are two steps, and other requests come in between. INCREX and INCRBY add and "
                          "answer in a single step.", passed, counted)
    for _ in range(2):
        passed = together(10, "/pin/411001", trial_key(used=15)).count(200)
        if passed != 5:
            why = ("All of them looked at the quota before the first one was counted, so the count must have the last word: use_quota() "
                   "returns -1 when a request does not fit any more." if passed > 5 else "Every lookup that still fits into the day must get "
                   "through.")
            return report("daily_quota", False, f"A trial key had 5 lookups left and sent 10 at the same moment: {passed} got through. {why}",
                          5, passed)
    key = fresh("free")
    if apart := came_apart(quota_name(key), lambda: codes(LB, key, 1)):
        return report("daily_quota", False, f"The day's counter has a lifetime, but it reaches Redis as a separate command: {apart}. If the app "
                      "stops between the two, that counter stays for ever. Use INCREX, which does both, or one transaction, a pipeline with "
                      "transaction=True.", "one step", "two steps")
    if R.ttl(quota_name(key)) == -1:
        return report("daily_quota", False, "A partner who asks only once on a day leaves a counter that stays for ever: after one single lookup, it has no lifetime. A counter that does not exist "
                      "yet cannot get one, so the first step must be the count, and its end comes after it.", "a lifetime after the first lookup", "TTL -1, no lifetime")
    key, note = trial_key(used=18), ""
    if bulk(LB, key, 3).status_code == 429 and int(R.get(quota_name(key)) or 0) > 18:
        note = (" One thing could be better: a refused bulk of 3 used up the last 2 lookups of the day. An upper bound in INCREX, or a look at "
                "the quota before anything is counted, leaves them to the partner.")
    report("daily_quota", True, f"20 of 24 went through, then Retry-After: {ra}, the seconds until midnight in India. A bulk of 10 counts "
           "as 10, only 5 of 10 lookups at one moment got the last 5 of a day, and the counter ends a minute after the day." + note)


def my_address() -> str:
    s = socket.create_connection(("lb", 8080), timeout=WAIT)
    try:
        return s.getsockname()[0]
    finally:
        s.close()


def phone() -> str:
    return "+919" + "".join(random.choice("0123456789") for _ in range(9))


def ask_code(number: str, base: str = LB, **kw) -> requests.Response:
    return call("POST", base + "/otp", json={"phone": number}, **kw)


def sent_to(numbers: set[str]) -> int:
    return sum(1 for m in R.lrange("sms:outbox", -2000, -1) if json.loads(m).get("to") in numbers)


def clear_ip_counts():
    for k in R.scan_iter("otp:ip:*", count=1000):
        R.delete(k)


def wrong_wait(refusal: requests.Response, since: float) -> tuple | None:
    """Retry-After for a limit over 10 minutes: 600, or the exact wait when the first code went out at `since`. None when it is right."""
    ra = refusal.headers.get("Retry-After", "")
    if ra.isdigit() and 600 - (time.time() - since) - 2 <= int(ra) <= 600:
        return None
    said = f"says Retry-After: {ra}" if ra else "has no Retry-After"
    return (f"The refusal {said}. The next code can go out when the oldest one is 10 minutes old, so tell the visitor to wait 600 seconds: "
            "too_many(..., 600)."), 600, ra or "nothing"


def is_a_time(member: str) -> bool:
    """Is this log entry's member the time itself, in whole microseconds or coarser (in s, ms or us, as a Lua script gets it from
    Redis' TIME)? Two requests can have the same one. An id, or a time with finer digits (time.time_ns()), is not one of these."""
    if not re.fullmatch(r"\d{10,19}(\.\d{1,12})?", member):
        return False
    t = Decimal(member)
    unit = min((1, 10**3, 10**6, 10**9), key=lambda u: abs(float(t) / u - time.time()))
    micro = t * 10**6 / unit
    return abs(float(t) / unit - time.time()) < 5000 and abs(micro - round(micro)) < Decimal("0.13")


SAME_MEMBER = ("Each entry's member in the log is the time itself, and Redis gives requests that arrive together the same time, to the "
               "microsecond. A set keeps a member only once: the second request overwrites the first, the log counts one too few, and a "
               "fourth code goes out. Give every request a member of its own: send a random id to the script, for example "
               "os.urandom(8).hex(), and use the time only as the score.")


def not_awaited(name: str) -> str:
    """Python writes it to the log when an async function was called and nobody waited for it. A sentence about it, or nothing."""
    time.sleep(0.3)
    if not any(f"'{name}' was never awaited" in log_of(port, start) for port, start in APP["logs"].items()):
        return ""
    return (f" The app's log says: \"coroutine '{name}' was never awaited\". Without await there is no answer yet, only a coroutine, and that always counts as True.")


def otp_per_phone():
    clear_ip_counts()
    number = phone()
    name = f"otp:phone:{number}"
    asked = time.time()
    answers = [ask_code(number) for _ in range(5)]
    st = [r.status_code for r in answers]
    if any(s not in (200, 429) for s in st):
        return crashed("otp_per_phone", f"POST /otp answered {', '.join(map(str, st))}.")
    sent = sent_to({number})
    if sent > st.count(200):
        return report("otp_per_phone", False, f"Of 5 requests for one number, {st.count(429)} were refused, but {sent} codes were sent. "
                      "Check the limit first: a refused request must not send a message.", "3 sent, 2 refused", f"{sent} sent")
    if sent == 5:
        return report("otp_per_phone", False, "5 sign-in codes went to one phone number in a few seconds, 5 paid messages. "
                      "Allow at most 3 per number in 10 minutes." + not_awaited("allow_in_window"), "3 sent, 2 refused", "5 sent")
    if sent != 3 or st.count(429) != 2:
        return report("otp_per_phone", False, f"Of 5 requests for one number, {sent} codes were sent and {st.count(429)} refused.",
                      "3 sent, 2 refused with 429", f"{sent} sent, {st.count(429)} refused")
    if wrong := wrong_wait(answers[-1], asked):
        return report("otp_per_phone", False, *wrong)
    ttl, kind = R.ttl(name), R.type(name)
    if ttl == -2:
        return report("otp_per_phone", False, f"No otp:phone:{number} key in Redis: count each number under otp:phone:<number>.")
    if ttl == -1 or ttl > 700:
        return report("otp_per_phone", False, f"otp:phone:{number} never expires (or lives far longer than 10 minutes): give it "
                      "a lifetime as long as the window.")
    if ttl < 600 - (time.time() - asked) - 5:
        return report("otp_per_phone", False, f"otp:phone:{number} lives for only {ttl} seconds more, right after the codes were sent. Then the number may ask again, and the limit is 3 codes in 10 minutes: "
                      "the window is 600 seconds, and the key has to live as long.", "about 600 s", f"{ttl} s")
    # Ten minutes later the number may ask again. The test cannot wait that long, so it moves the count's clock.
    if kind == "string":
        R.expire(name, 300)
        ask_code(number)
        if R.ttl(name) > 301:
            return report("otp_per_phone", False, "A refused request started the 10 minutes again: with 5 minutes left, one more try set "
                          "them back to 10. Somebody who keeps trying would never get a code again. Set the lifetime only when "
                          "the key has none (EXPIRE has an option for that: NX).", "5 minutes left", "10 minutes left")
    elif kind == "zset":
        if R.zcard(name) > 3:
            return report("otp_per_phone", False, f"The log holds {R.zcard(name)} entries after 3 codes and 2 refusals: the refused requests "
                          "are in it too. Somebody who keeps trying would never get a code again. Add an entry only when the "
                          "request is allowed.", "3 entries", f"{R.zcard(name)} entries")
        entries = R.zrange(name, 0, -1, withscores=True)
        unit = min((1, 1e3, 1e6, 1e9), key=lambda u: abs(entries[-1][1] / u - time.time()))  # seconds, ms, ...
        R.zadd(name, {member: score - 540 * unit for member, score in entries}, xx=True)
        if ask_code(number).status_code == 200:
            return report("otp_per_phone", False, "9 minutes after its 3 codes, the number got a fourth one. The limit is 3 in any 10 minutes: the script removes entries that still count. Is the window "
                          "that it subtracts from the time 600 seconds?", "429", "200")
        R.zadd(name, {member: score - 601 * unit for member, score in entries}, xx=True)
        if ask_code(number).status_code != 200:
            return report("otp_per_phone", False, "10 minutes after its 3 codes, the number was still refused. Remove the entries that are "
                          "older than the window before you count the rest.", "200", "429")
    members = []
    for _ in range(4):  # two limits are asked before a code is sent, and between them the requests drift apart: one round is not enough
        clear_ip_counts()
        number = phone()
        st = together(12, "/otp", data={"phone": number})
        if odd := [s for s in st if s not in (200, 429)]:
            return crashed("otp_per_phone", f"Of 12 requests for one number at the same moment, {len(odd)} were answered with {odd[0]}.")
        if kind == "zset":
            members += R.zrange(f"otp:phone:{number}", 0, -1)
        if (sent := sent_to({number})) > 3:
            if members and all(map(is_a_time, members)):
                return report("otp_per_phone", False, SAME_MEMBER, "an id for each request", f"the time as the member, {sent} sent")
            return report("otp_per_phone", False, f"One after the other, a number gets 3 codes. But 12 requests at the same moment got {sent}, all "
                          "paid for: each looked at the count before the others had added theirs. Let Redis count and add in one step, in a "
                          "Lua script as in chapter 6.", "3 sent", f"{sent} sent")
    if members and all(map(is_a_time, members)):  # by luck no two were the same this time
        return report("otp_per_phone", False, SAME_MEMBER, "an id for each request", f"the time as the member: {members[0]}")
    clear_ip_counts()
    number = phone()
    name = f"otp:phone:{number}"
    if apart := came_apart(name, lambda: ask_code(number)):
        stays = "the key stays in Redis for ever" if kind == "zset" else "the count stays for ever, and after 3 codes that number never gets one again"
        return report("otp_per_phone", False, f"The key has a lifetime, but it reaches Redis as a separate command: {apart}. If the app stops between "
                      f"the two, {stays}. Send both in one step: a Lua script, a transaction, or INCREX with ENX.", "one step", "two steps")
    if R.ttl(name) == -1:
        return report("otp_per_phone", False, f"A number that asks only once leaves a key that stays for ever: after one single request, {name} has no lifetime. A key that does not "
                      "exist yet cannot get one, so the entry must come first, and EXPIRE after it.", "a lifetime after the first request", "TTL -1, no lifetime")
    clear_ip_counts()
    report("otp_per_phone", True, "5 requests for one number: 3 codes sent, 2 refused with 429 and the right wait, 12 requests at one moment "
           "got 3 as well, and 10 minutes later the number may ask again. Nobody can bury one phone in paid messages.")


def otp_per_ip():
    clear_ip_counts()
    numbers = [phone() for _ in range(13)]
    asked = time.time()
    answers = [ask_code(n) for n in numbers]
    st = [r.status_code for r in answers]
    if any(s not in (200, 429) for s in st):
        return crashed("otp_per_ip", f"POST /otp answered {', '.join(map(str, sorted(set(st))))}.")
    sent = sent_to(set(numbers))
    if sent > st.count(200):
        return report("otp_per_ip", False, f"Of 13 requests from one address, {st.count(429)} were refused, but {sent} codes were sent. Ask about the address first: a refused request must not send a "
                      "message.", "10 sent, 3 refused", f"{sent} sent, {st.count(429)} refused")
    if sent > 10:
        return report("otp_per_ip", False, f"One address asked for codes for 13 different numbers and {sent} were sent: that is "
                      "SMS pumping. Allow at most 10 per address in 10 minutes.", "10 sent", f"{sent} sent")
    if sent < 10:
        return report("otp_per_ip", False, f"Only {sent} of 13 codes were sent from one address; 10 should be.", "10 sent", f"{sent} sent")
    mine = my_address()
    if not R.exists(f"otp:ip:{mine}"):
        found = [k for k in R.scan_iter("otp:ip:*", count=1000)]
        if found:
            return report("otp_per_ip", False, f"The address counted is {found[0].split(':', 2)[2]}, but this visitor came from "
                          f"{mine}. That is the load balancer's address, the same for every visitor: one person's codes would "
                          "use up everyone's. Read X-Forwarded-For, which the load balancer sets.")
        return report("otp_per_ip", False, "No otp:ip:<address> key in Redis: count each address under otp:ip:<address>.")
    if (ttl := R.ttl(f"otp:ip:{mine}")) != -1 and ttl < 600 - (time.time() - asked) - 5:
        return report("otp_per_ip", False, f"otp:ip:{mine} lives for only {ttl} seconds more, right after the codes were sent, and then the address may ask again. The limit is 10 codes in 10 minutes: "
                      "the window is 600 seconds.", "about 600 s", f"{ttl} s")
    if wrong := wrong_wait(answers[-1], asked):
        return report("otp_per_ip", False, *wrong)
    # Straight to one copy, past the load balancer: a header with two addresses, then none at all.
    r = ask_code(phone(), base=ONE, headers={"X-Forwarded-For": "198.51.100.7, 203.0.113.9"})
    if R.exists("otp:ip:198.51.100.7") or not R.exists("otp:ip:203.0.113.9"):
        return report("otp_per_ip", False, "With X-Forwarded-For: 198.51.100.7, 203.0.113.9 the code was not counted under 203.0.113.9. A "
                      "load balancer adds its entry at the end; everything before it came from the visitor and can be a lie. Take "
                      "the last entry, without the space.", "otp:ip:203.0.113.9", f"answer {r.status_code}")
    if (st := ask_code(phone(), base=ONE).status_code) not in (200, 429):
        return report("otp_per_ip", False, f"A request without an X-Forwarded-For header was answered with {st}. Then nobody passed an "
                      "address on, so use the address of the connection itself, request.client.host.", 200, st)
    if st == 200:  # this connection comes from the test's own address, and that has used up its ten
        other = next((k for k in R.scan_iter("otp:ip:*", count=1000) if k not in (f"otp:ip:{mine}", "otp:ip:203.0.113.9")), "another name")
        return report("otp_per_ip", False, f"A request without an X-Forwarded-For header was counted under {other}. When nobody passed an address on, count the address of the connection itself, "
                      "request.client.host: otherwise all these visitors share one count.", f"otp:ip:{mine}", other)
    # The test's own address has used up its ten. Whatever it asks for now must take nothing from the number's owner.
    owner = phone()
    tries = [ask_code(owner).status_code for _ in range(3)]
    if tries == [429] * 3 and ask_code(owner, base=ONE, headers={"X-Forwarded-For": "198.51.100.20"}).status_code == 429:
        return report("otp_per_ip", False, "An address that had used up its ten asked three times for somebody else's number. All three were "
                      "refused, and then the owner of that number, from another address, was refused too: the refused requests had used up the "
                      "number's three codes. Ask about the address first, and about the number only when the address was fine.", 200, 429)
    report("otp_per_ip", True, f"13 numbers from one address: 10 codes sent, then 429, counted under otp:ip:{mine}, the visitor's real "
           "address from the load balancer. What a refused visitor asks for takes nothing from the owner of the number.")


PAUSED = {}  # what happened while Redis was paused, and right after (measured once, for both tasks)


def redis_paused() -> dict:
    """Pauses Redis for 2.5 s and asks for a lookup and a code meanwhile, both at once. Then, with Redis healthy again:
    two bulk lookups of 10 from one key, and 4 codes for one number. A right app gives Redis only 0.2 s, and on a busy computer a healthy
    Redis needs longer now and then: so whatever looks wrong is asked once more before it counts. A wrong answer is wrong every time."""
    if PAUSED:
        return PAUSED
    out, begun, settled = {}, [], client_settings() is None

    def ask(method: str, path: str, key: str | None, body: dict | None):
        begun.append(t0 := time.time())
        try:
            r = call(method, LB + path, key, timeout=2.0, json=body)
            return r.status_code, time.time() - t0, r
        except requests.RequestException:
            return None, time.time() - t0, None

    for _ in range(3):
        clear_ip_counts()
        for _ in range(4):
            call("GET", LB + "/pin/411001", fresh("calm"))  # connections ready while Redis is fine
        number = phone()
        out.update(key=fresh("calm"), logs={port: log_state(port)[0] for port in APP["logs"]})
        R.execute_command("CLIENT", "PAUSE", 2500, "ALL")
        t_end = time.time() + 2.5
        with ThreadPoolExecutor(2) as pool:
            pin = pool.submit(ask, "GET", "/pin/411001", out["key"], None)
            otp = pool.submit(ask, "POST", "/otp", None, {"phone": number})
            out.update(pin=pin.result(), otp=otp.result())
        time.sleep(max(0, t_end - time.time()) + 0.6)  # Redis answers again; anything queued has run
        out["sent"] = sent_to({number})
        quick = all(status is not None and secs <= 1.0 for status, secs, _ in (out["pin"], out["otp"]))
        if max(begun) < t_end - 1 and (quick or not settled):  # without the three settings, the wait is no surprise
            break
    clear_ip_counts()
    out["lag"] = 0.0  # how long a lookup takes on this computer now, with Redis healthy: about 0.03 s when it has time
    for _ in range(4):
        t0 = time.time()
        call("GET", LB + "/pin/411001", fresh("calm"))  # connections ready again
        out["lag"] = max(out["lag"], time.time() - t0)
    for _ in range(4):
        time.sleep(1.2)
        key, t0 = fresh("well"), time.time()
        out["bulks"] = [bulk(LB, key, 10).status_code, bulk(LB, key, 10).status_code]
        out["slow"] = time.time() - t0 >= 0.8  # a second later, the second one fits too
        if out["bulks"] == [200, 429]:
            break
    for _ in range(3):
        clear_ip_counts()
        number = phone()
        out["codes"] = [ask_code(number).status_code for _ in range(4)]
        if out["codes"] == [200, 200, 200, 429]:
            break
    PAUSED.update(out)
    return PAUSED


def logged() -> list[str] | None:
    """What the app has written to its logs since the pause began, line by line. None when no log can be read from here."""
    if not any(log_file(port).exists() for port in PAUSED["logs"]):
        return None
    return [line for port, start in PAUSED["logs"].items() for line in log_of(port, start).splitlines() if line.strip()]


def client_settings() -> str | None:
    """What is wrong with the three settings of the Redis client. A pause shows only the wait for an answer, not the one for a connection, and
    one more try costs only 0.2 seconds, so the code is read. Whatever is unclear in it counts as fine."""
    try:
        made = [s for s in ast.parse(source("limiter.py")).body if isinstance(s, ast.Assign) and ast.unparse(s.targets[0]) == "r" and isinstance(s.value, ast.Call)]
    except (SyntaxError, ValueError):
        return None
    if not made or any(k.arg in (None, "connection_pool") for k in made[-1].value.keywords) or ast.unparse(made[-1].value.func).split(".")[-1] not in ("Redis", "from_url"):
        return None  # the settings stand somewhere else
    if len(made) > 1 and not made[-1].value.keywords[2:]:
        return f"limiter.py makes the client r {len(made)} times, and the last one, in line {made[-1].lineno}, has none of the settings. Only that one is used: keep a single client."
    given = {k.arg: k.value for k in made[-1].value.keywords}
    for name, what in (("socket_timeout", "an answer"), ("socket_connect_timeout", "a new connection")):
        if name not in given:
            return f"{name} is missing in the Redis client, so the wait for {what} may still take 5 seconds. Both timeouts are 0.2."
        value = given[name].value if isinstance(given[name], ast.Constant) else None
        if isinstance(value, (int, float)) and value > 0.5:
            return f"{name} is {value:g} in the Redis client. The unit is seconds, and 0.2 of them are enough for {what}."
    retry = given.get("retry")
    if retry is None:
        return "retry is missing in the Redis client, so redis-py tries a failed call up to 10 more times and pays the timeout every time. One try is enough."
    if isinstance(retry, ast.Call) and ast.unparse(retry.func).split(".")[-1] == "Retry":
        more = retry.args[1] if len(retry.args) > 1 else next((k.value for k in retry.keywords if k.arg == "retries"), None)
        if isinstance(more, ast.UnaryOp) or isinstance(more, ast.Constant) and more.value:
            return (f"retry allows {ast.unparse(more)} more {'try' if ast.unparse(more) == '1' else 'tries'} after the first one, and each pays the timeout again. The second argument of Retry is how many more "
                    "tries there may be: 0.")
    return None


def catches(name: str, functions: set[str]) -> bool:
    """Is there an except in one of these functions of the learner's file?"""
    try:
        found = [f for f in ast.walk(ast.parse(source(name))) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name in functions]
    except (SyntaxError, ValueError):
        return False
    return any(isinstance(n, ast.ExceptHandler) for f in found for n in ast.walk(f))


def fail_open():
    out = redis_paused()
    status, secs, _r = out["pin"]
    settings = client_settings()
    if (status is None or secs > 1.0) and not settings and out["lag"] > 0.3:
        return report("fail_open", False, BUSY)
    if status is None:
        if settings:
            why = settings
        elif "socket_timeout" in source("limiter.py"):
            why = ("limiter.py has a timeout, but redis-py also tries a failed call again, up to 10 more times, and pays the timeout "
                   "every time. Tell the client in its retry setting to try only once.")
        else:
            why = ("The app waits for Redis. Give the Redis client in limiter.py timeouts of a fraction of a second, and one try "
                   "instead of eleven.")
        return report("fail_open", False, f"With Redis not answering, a lookup waited more than 2 seconds. {why}", "200 within 1 s", "no answer in 2 s")
    if status == 500:
        found = last_crash("pin_lookup")
        if found and not found[0].startswith("redis."):
            return report("fail_open", False, f"With Redis not answering, a lookup got 500. {named(*found)}", 200, 500)
        mine = [line for line in (found[1] if found else []) if line[0] == "app.py" and line[2] != "pin_lookup"]
        tried = (f" There is an except in guard(), but it did not catch this one: the error comes from line {mine[-1][1]} of app.py, \"{mine[-1][3]}\". Is that line inside the try, and is it "
                 "redis.RedisError that you catch? (Python's own TimeoutError is another one.)" if mine and catches("app.py", {line[2] for line in found[1]}) else
                 " Next, catch redis.RedisError in guard() and let the lookup through.")
        return report("fail_open", False, f"With Redis not answering, a lookup got 500 after {secs:.2f} s. The wait is short now.{tried}", 200, 500)
    if status != 200:
        return report("fail_open", False, f"With Redis not answering, a lookup got {status}. Lookups should fail open: served.", 200, status)
    if secs > 1.0:
        return report("fail_open", False, f"With Redis not answering, the lookup took {secs:.2f} s. A shorter timeout and a single try keep "
                      "Pinpoint fast while Redis is in trouble.", "under 1 s", f"{secs:.2f} s")
    if out["bulks"] != [200, 429]:
        if out["bulks"] == [200, 200] and out["slow"]:
            return report("fail_open", False, BUSY)
        if out["bulks"] == [200, 200]:
            return report("fail_open", False, "Lookups survive the pause, but now nobody is limited any more: with Redis healthy again, two bulk "
                          "lookups of 10 right after each other both went through. A 429 is an exception too, and guard() catches "
                          "it. Catch only redis.RedisError.", "200, then 429", "200, then 200")
        return report("fail_open", False, "Lookups survive the pause, but with Redis healthy again two bulk lookups of 10 right after each other "
                      f"were answered with {out['bulks'][0]} and {out['bulks'][1]}. The limits should work as before.",
                      "200, then 429", f"{out['bulks'][0]}, then {out['bulks'][1]}")
    lines = logged()
    if lines is not None and not any(out["key"] in line for line in lines):
        return report("fail_open", False, f"With Redis not answering, the lookup was served in {secs:.2f} s, but the app's log says nothing "
                      "about its key. Somebody has to know that there is no limit now: where guard() catches the error, write a warning with "
                      "the key and the error, with log.warning(). (print() does not show up in the log at once.)", "a line with the key",
                      "no such line")
    if lines is not None:
        at = next(i for i, line in enumerate(lines) if out["key"] in line)
        if not re.search("timeout|timed out|connection", lines[at] + "".join(lines[at + 1:at + 80] if any("Traceback" in x for x in lines[at + 1:at + 3]) else []), re.I):
            return report("fail_open", False, f"The lookup was served, and the log has a line with its key: \"{lines[at].strip()[:150]}\". It does not say what was wrong with Redis. Write the error into "
                          "it too: that is what somebody looks for who reads it at night.", "the key and the error", "only the key")
    if settings:
        return report("fail_open", False, f"The lookup was served in {secs:.2f} s, with a warning in the log. One thing is left in limiter.py: {settings}", "0.2 s, 0.2 s and one try", "see limiter.py")
    report("fail_open", True, f"Redis stopped answering for 2.5 s and a lookup still got 200 in {secs:.2f} s, with a warning in the log. "
           "Afterwards the limits worked again. A broken limiter must not take the whole API down.")


def only_warned() -> bool:
    """Does the handler that answers 503 write a warning, and no error, to the log? Read from app.py; whatever is unclear counts as fine."""
    try:
        handlers = [n for n in ast.walk(ast.parse(source("app.py"))) if isinstance(n, ast.ExceptHandler)]
    except (SyntaxError, ValueError):
        return False
    texts = [t for t in ("\n".join(map(ast.unparse, h.body)) for h in handlers) if "503" in t]
    return any(re.search(r"\.(warning|warn|info|debug)\(", t) and not re.search(r"\.(error|exception|critical|fatal|log)\(", t) for t in texts)


def fail_closed():
    out = redis_paused()
    status, secs, r = out["otp"]
    if status is None and not client_settings() and out["lag"] > 0.3:
        return report("fail_closed", False, BUSY)
    if status is None:
        return report("fail_closed", False, "With Redis not answering, POST /otp waited more than 2 seconds. First make the Redis client "
                      "give up quickly (task fail_open).", "503 within 1 s", "no answer in 2 s")
    if out["sent"]:
        return report("fail_closed", False, f"With Redis not answering, a sign-in code was still sent (answer {status}), and every "
                      "unchecked SMS costs money. Answer 503 before anything is sent.", "0 sent", f"{out['sent']} sent")
    found = last_crash("send_code") if status == 500 else None
    if found and "HTTPException" in found[0]:  # the refusal itself failed: the reason stands behind it in the log
        errors = [e for port, start in APP["logs"].items() for e, _ in errors_in(log_of(port, start))]
        found = next((e for e in errors if "'encode'" in e), found[0]), found[1]
    if found and not found[0].startswith("redis."):
        return report("fail_closed", False, f"With Redis not answering, POST /otp got 500. {named(*found)}", 503, 500)
    if found and any(line[0] == "sms.py" for line in found[1]):
        return report("fail_closed", False, "With Redis not answering, POST /otp got 500, and the error comes from sms.py: your code was about to send the message although the limits had not said yes. "
                      "(Here the SMS goes through the same Redis and failed too. A real provider would have sent it.) Ask the limits first, and answer 503 when they cannot be asked.", 503, 500)
    if status != 503:
        return report("fail_closed", False, f"With Redis not answering, POST /otp got {status}. Fail closed with 503 Service "
                      "Unavailable and a Retry-After, so the visitor knows to try again.", 503, status)
    if "Retry-After" not in r.headers:
        return report("fail_closed", False, "The 503 has no Retry-After header: say how long to wait (60 seconds is fine).")
    if not r.headers["Retry-After"].strip().isdigit() or int(r.headers["Retry-After"]) < 1:
        return report("fail_closed", False, f"The 503 says Retry-After: {r.headers['Retry-After']}. A client reads a whole number of seconds there, as text: \"60\" is fine.", "60", r.headers["Retry-After"])
    try:
        detail = str(r.json().get("detail") or "").strip()
    except (ValueError, AttributeError):
        detail = ""
    if len(detail) < 5 or detail == "Service Unavailable":  # the last one is what stands there when no detail was given
        return report("fail_closed", False, "The 503 does not say what is wrong. Give the exception a detail that a person can read: the partner who wants to sign in sees it.",
                      "a sentence in detail", detail or "nothing")
    if out["codes"] != [200, 200, 200, 429]:
        return report("fail_closed", False, "While Redis was away the answer was right, but with Redis healthy again 4 requests for one number "
                      f"were answered with {', '.join(map(str, out['codes']))}. A check that says no is still a 429, and only "
                      "redis.RedisError becomes a 503.", "200, 200, 200, 429", ", ".join(map(str, out["codes"])))
    lines = logged()
    if lines is not None and not any(out["key"] not in line for line in lines):
        return report("fail_closed", False, f"With Redis not answering, POST /otp got 503 in {secs:.2f} s and sent nothing, but the app's log "
                      "says nothing about it. Nobody can sign in now, and somebody has to know: write an error to the log, with log.error(), "
                      "before the 503.", "a line in the log", "no line")
    if only_warned():
        return report("fail_closed", False, "The line about the sign-in codes is only a warning in the log. A lookup without a limit is a warning, but now nobody can sign in, and somebody has to act: "
                      "log.error().", "log.error()", "log.warning()")
    # An address that has used up its ten, straight to one copy: the number that it asks for must not be asked about.
    place, owner = "198.51.100.77", phone()
    R.zadd(f"otp:ip:{place}", {uuid.uuid4().hex: time.time() for _ in range(10)})
    R.expire(f"otp:ip:{place}", 60)
    refused = ask_code(owner, base=ONE, headers={"X-Forwarded-For": place}).status_code
    if refused == 429 and R.exists(f"otp:phone:{owner}"):
        return report("fail_closed", False, "While Redis was away the answer was right. But with Redis healthy again, an address that had used up its ten was refused, and its request was counted for the "
                      "phone number all the same. Ask about the number only when the address was fine (chapter 9): otherwise a stranger can use up somebody's three codes.", "nothing counted", "one of three used up")
    report("fail_closed", True, f"With Redis down, POST /otp answered 503 in {secs:.2f} s, wrote it to the log and sent nothing. Lookups "
           "fail open, paid messages fail closed: each choice follows what a mistake would cost.")


CHAPTERS = {
    "why-limits": ("01-why-limits", ONE, [count_per_key, answer_429]),
    "fixed-window": ("02-fixed-window", ONE, [window_any_size, retry_after_exact]),
    "sliding-window": ("03-sliding-window", ONE, [sliding_log, sliding_counter]),
    "token-bucket": ("04-token-bucket", ONE, [token_bucket, request_cost]),
    "01-shared-limit": ("05-shared-limit", LB, [per_key_limit, keys_expire]),
    "atomic-limits": ("06-atomic-limits", LB, [atomic_bucket, atomic_cost]),
    "02-global-limit": ("07-global-limit", LB, [global_limit, plan_limits]),
    "quotas-and-headers": ("08-quotas-and-headers", LB, [daily_quota, ratelimit_headers]),
    "one-time-codes": ("09-one-time-codes", LB, [otp_per_phone, otp_per_ip]),
    "redis-down": ("10-redis-down", LB, [fail_open, fail_closed]),
}

chapter = os.environ.get("LABBOX_CHAPTER", "")


def after_silence(base: str) -> str:
    """A request got no answer in time. What about the app now? "stuck": a copy of it answers nothing at all, as with a loop without an end.
    "slow": it answers, and the computer is slow, so the computer was the reason, probably. Otherwise "alive"."""
    t0, asks = time.time(), 1 if base == ONE else 6
    try:
        for _ in range(asks):
            call("GET", base + "/health", timeout=5)
    except requests.RequestException:
        return "stuck"
    return "slow" if crowded() or time.time() - t0 > 0.3 * asks else "alive"


for cid, (folder, base, checks) in CHAPTERS.items():
    if chapter and cid != chapter:
        continue
    problem = up(folder, base, both=base == LB)
    for check in checks:
        if problem:
            report(check.__name__, False, problem)
            continue
        for once_more in (True, False):  # every check uses new keys and numbers, so it can begin again
            try:
                check()
            except labbox_k6.LoadTestError as e:
                report(check.__name__, False, f"The load test could not run: {e}")
            except redis.RedisError as e:
                report(check.__name__, False, f"The check could not reach the lab's Redis ({e}). {BUSY if crowded() else 'Is the lab machine running?'}")
            except requests.ReadTimeout:
                now = after_silence(base)
                if once_more and now == "slow" and time.time() - BEGAN < 60:
                    continue
                said = f"The app did not answer a request within {WAIT} seconds. {maybe_busy()}{STUCK} Then restart the app: cd /workspace/{folder} && bash run.sh"
                if now == "stuck":
                    problem = said  # the chapter's other task would only wait as long again
                report(check.__name__, False, said)
            except requests.RequestException as e:
                log = "/tmp/pinpoint-8001.log" if base == ONE else "/tmp/pinpoint-800*.log"
                report(check.__name__, False, f"A request to the app failed: {str(e)[:200]}. The end of the log may say why: tail -n 8 {log}")
            break
