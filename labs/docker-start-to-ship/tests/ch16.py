"""Chapter 16: structured logs with a request id; log rotation on every service."""
import json
import re
import time
import urllib.request
import uuid

from common import Fail, commands_of, docker, need_applied, need_container, need_project

UP = "docker compose up -d --build --wait"
NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def json_logs(here: str) -> str:
    need_project(here, UP)
    c = need_container("busboard-api-1", f"Start the project: {UP}")
    env = dict(e.split("=", 1) for e in c["Config"]["Env"])
    if env.get("LOG_FORMAT") != "json":
        need_applied(here, ["api"], UP)  # the file may be right already
        raise Fail("The API that runs now still writes text: LOG_FORMAT is not json in its environment. After a change in compose.yaml: "
                   "docker compose up -d --wait", expected="LOG_FORMAT is json", actual="LOG_FORMAT is " + (repr(env["LOG_FORMAT"]) if "LOG_FORMAT" in env else "not set"))
    rid = f"labbox-{uuid.uuid4().hex[:8]}"
    req = urllib.request.Request("http://127.0.0.1:8080/api/arrivals", headers={"X-Request-ID": rid})
    try:
        NO_PROXY.open(req, timeout=10).read()
    except OSError as e:
        raise Fail(f"The board on port 8080 did not answer ({e}).")
    time.sleep(1)
    logs = docker("logs", "--since", "120s", "busboard-api-1")
    lines = [l for l in (logs.stdout + logs.stderr).splitlines() if l.strip()]
    bad = []
    mine = None
    reloader = ("Will watch for changes", "Uvicorn running on", "Started reloader process", "Stopping reloader process")
    for line in lines:
        try:
            data = json.loads(line)
        except ValueError:
            if not any(r in line for r in reloader):  # --reload's supervisor (development only) speaks before the app loads
                bad.append(line)
            continue
        if data.get("request_id") == rid:
            mine = data
    if bad:
        raise Fail("Some of the API's log lines are not JSON.", expected="every line a JSON object", actual=bad[0][:160])
    if mine is None:
        raise Fail("Check sent a request with its own X-Request-ID through the web front, and no API log line "
                   "carries it.", expected=f'"request_id": "{rid}"', actual=f"{len(lines)} lines, none with that id")
    for key in ("level", "msg", "status", "path"):
        if key not in mine:
            raise Fail(f"The request's log line has no {key}.", actual=json.dumps(mine)[:200])
    return ("Every API log line is now a JSON object, and the request that Check sent through the web front appears "
            "with its own id, its status and how long it took: searchable, countable, and traceable across services.")


def _megabytes(size: str) -> float:
    """10m, 10M, 10mb, 10240k and 10000000 all mean 10 MB; 0 for a text that is no size."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?) ?([kmg]?)(?:i?b)?", size.strip().lower())
    if not m:
        return 0
    return float(m[1]) / 1e6 if not m[2] else float(m[1]) * {"k": 1 / 1024, "m": 1, "g": 1024}[m[2]]


def log_rotation(here: str) -> str:
    need_project(here, UP)
    for svc in ("db", "cache", "api", "feed", "web"):
        lc = need_container(f"busboard-{svc}-1", f"Start the project: {UP}")["HostConfig"]["LogConfig"]
        opts = lc.get("Config") or {}
        size, files = opts.get("max-size") or "none", opts.get("max-file") or "none"
        if (lc.get("Type"), _megabytes(size), files) != ("local", 10, "3"):
            need_applied(here, [svc], UP)
            bytes_only = " A size without a unit means bytes." if size.isdigit() else ""
            raise Fail(f"{svc} does not keep its log the way the task asks.{bytes_only} After a change in compose.yaml: docker compose up -d --wait",
                       expected="driver local, max-size 10m, max-file 3", actual=f"driver {lc.get('Type')}, max-size {size}, max-file {files}")
    copies = len(re.findall(r"driver:\s*[\"']?local", commands_of(f"{here}/compose.yaml")))
    if copies > 1:
        raise Fail(f"All five log the right way, but the setting stands {copies} times in compose.yaml. Write it once, in a shared block "
                   "with an anchor, and merge it into each service.", expected="one block", actual=f"{copies} copies")
    return ("All five services log through the local driver with rotation (3 files of 10 MB at most): a chatty or "
            "broken service can no longer fill the disk with logs.")
